"""Load transcripts into database"""

import csv
import logging
from collections import defaultdict
from dataclasses import dataclass
from itertools import chain
from typing import Generator, Iterable, Optional, TextIO, TypedDict

import click
from pydantic import ValidationError

from gens.constants import ENSEMBL_CANONICAL
from gens.models.annotation import ExonFeature, TranscriptRecord, UtrFeature
from gens.models.genomic import GenomeBuild

LOG = logging.getLogger(__name__)

CanonicalTranscripts = set[tuple[str, str, str]]


def parse_ensembl_canonical(
    gene_table: Iterable[str], transcript_table: Iterable[str]
) -> CanonicalTranscripts:
    """Resolve canonical transcripts from a matching pair of Ensembl core dumps."""
    genes_by_canonical_id = {}
    for fields in csv.reader(gene_table, delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(fields) not in (16, 17):
            raise ValueError("Invalid Ensembl core gene table row")
        # Both core layouts end with canonical_transcript_id, stable_id, version and two dates.
        canonical_id, gene_stable_id = fields[-5:-3]
        if canonical_id not in (r"\N", "0"):
            genes_by_canonical_id[canonical_id] = (fields[0], gene_stable_id)

    canonical = set()
    for fields in csv.reader(transcript_table, delimiter="\t", quoting=csv.QUOTE_NONE):
        if len(fields) not in (17, 18):
            raise ValueError("Invalid Ensembl core transcript table row")
        # transcript_id and gene_id are the internal database keys.
        gene = genes_by_canonical_id.pop(fields[0], None)
        if gene is None:
            continue
        gene_id, gene_stable_id = gene
        if fields[1] != gene_id:
            raise ValueError("The Ensembl gene and transcript tables disagree")
        transcript_stable_id, version = fields[-4:-2]
        canonical.add((gene_stable_id, transcript_stable_id, version))
    if not canonical:
        raise ValueError("No canonical transcripts matched between the Ensembl tables")
    if genes_by_canonical_id:
        raise ValueError(
            "Canonical transcript IDs from the gene table are missing in the transcript table"
        )
    LOG.info("%s Ensembl canonical transcript IDs loaded", len(canonical))
    return canonical


@dataclass
class GTFEntry:
    seqname: str
    start: int
    end: int
    feature: str
    strand: str
    attribs: dict[str, str]
    is_canonical: bool


class TranscriptEntry(TypedDict):
    """Represents a single transcript entry in an GTF file"""

    chrom: str
    genome_build: int
    gene_name: str
    start: int
    end: int
    strand: str
    transcript_id: str
    transcript_biotype: str
    mane: Optional[str]
    hgnc_id: Optional[str]
    refseq_id: Optional[str]
    features: list


# FIXME: Reduce complexity to satisfy flake8 warnings
def build_transcripts(
    transc_file: TextIO,
    mane_file: TextIO | None,
    genome_build: GenomeBuild,
    *,
    canonical_transcripts: CanonicalTranscripts | None = None,
) -> Iterable[TranscriptRecord]:
    """Build transcript records from the GTF and the selection for its assembly."""
    mane_info = parse_mane_transc(mane_file) if mane_file is not None else {}

    annotated_mane_transc: dict[str, list[TranscriptRecord]] = defaultdict(list)
    transc_index: dict[str, TranscriptRecord] = {}
    n_lines = _count_file_len(transc_file)
    with click.progressbar(
        transc_file, length=n_lines, label="Processing transcripts"
    ) as progressbar:

        skipped_no_gene_name = 0

        for transc in _parse_transcript_gtf(progressbar, genome_build):
            transcript_id = transc.attribs.get("transcript_id")
            if not transcript_id:
                raise ValueError(f"Expected an ID, found: {transcript_id}")

            if transc.feature == "transcript":
                version = transc.attribs.get("transcript_version", "")
                mane_id = f"{transcript_id}.{version}" if version else transcript_id
                selected_mane = mane_info.get(mane_id, {}) if "." in mane_id else {}

                is_canonical = genome_build == GenomeBuild.HG38 and transc.is_canonical
                if not is_canonical and canonical_transcripts is not None:
                    is_canonical = (
                        transc.attribs.get("gene_id", ""),
                        transcript_id,
                        version,
                    ) in canonical_transcripts
                if not selected_mane and is_canonical:
                    selected_mane = {"mane_status": ENSEMBL_CANONICAL}

                if transc.attribs.get("gene_name") is None:
                    skipped_no_gene_name += 1
                    continue

                try:
                    transcript_entry = make_transcript_entry(
                        transcript_id, selected_mane, transc, genome_build
                    )
                except ValidationError as e:
                    LOG.warning(
                        "Skipping transcript %r: validation failed: %s",
                        transcript_id,
                        e,
                    )
                    continue
                transc_index[transcript_id] = transcript_entry
                annotated_mane_transc[transc.attribs["gene_name"]].append(
                    transcript_entry
                )
            elif transc.feature in ["exon", "three_prime_utr", "five_prime_utr"]:
                # add features to existing transcript
                if transcript_id in transc_index:
                    feature: ExonFeature | UtrFeature
                    if transc.feature == "exon":
                        feature = ExonFeature.model_validate(
                            {
                                "feature": transc.feature,
                                "start": transc.start,
                                "end": transc.end,
                                "exon_number": int(transc.attribs["exon_number"]),
                            }
                        )
                    else:
                        feature = UtrFeature.model_validate(
                            {
                                "feature": transc.feature,
                                "start": transc.start,
                                "end": transc.end,
                            }
                        )
                    transcript_obj = transc_index[transcript_id]
                    transcript_obj.features.append(feature)

    LOG.info(
        "%s transcripts skipped due to missing gene symbol ('gene_name' in the loaded GTF)",
        skipped_no_gene_name,
    )

    flat_transcripts = chain.from_iterable(annotated_mane_transc.values())
    return flat_transcripts


def make_transcript_entry(
    transcript_id: str,
    selected_mane: dict[
        str,
        str,
    ],
    transc: GTFEntry,
    genome_build: GenomeBuild,
) -> TranscriptRecord:

    return TranscriptRecord.model_validate(
        {
            "chrom": transc.seqname,
            "genome_build": genome_build.value,
            "gene_name": transc.attribs["gene_name"],
            "start": transc.start,
            "end": transc.end,
            "strand": transc.strand,
            "transcript_id": transcript_id,
            "transcript_biotype": transc.attribs["transcript_biotype"],
            "mane": selected_mane.get("mane_status"),
            "hgnc_id": selected_mane.get("hgnc_id"),
            "refseq_id": selected_mane.get("refseq_id"),
            "features": [],
        }
    )


def parse_mane_transc(mane_file: Iterable[str]) -> dict[str, dict[str, str]]:
    """Index the MANE summary by versioned Ensembl transcript ID."""
    mane_info: dict[str, dict[str, str]] = {}
    LOG.info("parsing mane transcripts")
    creader = csv.DictReader(mane_file, delimiter="\t")
    required_columns = {"Ensembl_nuc", "HGNC_ID", "RefSeq_nuc", "MANE_status"}
    if not required_columns.issubset(creader.fieldnames or []):
        raise ValueError("Invalid MANE summary header")
    for row in creader:
        mane_info[row["Ensembl_nuc"]] = {
            "hgnc_id": row["HGNC_ID"].replace("HGNC:", ""),
            "refseq_id": row["RefSeq_nuc"],
            "mane_status": row["MANE_status"],
        }
    LOG.info("%s MANE entries loaded", len(mane_info))
    return mane_info


def _parse_attribs(attributes_str: str) -> dict[str, str]:
    """
    Parse attribute strings.

    Example:
        Input: 'key1 "value1"; key2 "value2"'
        Output: {'key1': 'value1', 'key2': 'value2'}
    """
    attributes_dict: dict[str, str] = {}
    for attrib in attributes_str.split(";"):
        attrib = attrib.strip()

        if not attrib:
            continue

        key_value = attrib.split(" ", 1)

        if len(key_value) != 2:
            raise ValueError(f"Invalid attribute format: {attrib}")

        key, value = key_value
        clean_value = value.replace('"', "").strip()
        attributes_dict[key] = clean_value

    return attributes_dict


def _count_file_len(file: TextIO) -> int:
    """Count number of lines in file."""
    n_lines = sum(1 for _ in file)
    file.seek(0)  # reset file to begining
    return n_lines


def _parse_transcript_gtf(
    transc_file: Iterable[str], genome_build: GenomeBuild, delimiter: str = "\t"
) -> Generator[GTFEntry, None, None]:
    """Parse transcripts."""
    col_names = [
        "seqname",
        "source",
        "feature",
        "start",
        "end",
        "score",
        "strand",
        "frame",
        "attribute",
    ]

    target_features = ("transcript", "exon", "three_prime_utr", "five_prime_utr")
    LOG.debug("parsing transcripts")
    cfile = csv.DictReader(transc_file, col_names, delimiter=delimiter)
    for row_fields in cfile:
        seqname = row_fields["seqname"] or ""
        if seqname.startswith(("#!genome-build ", "#!genome-version ")):
            assembly = seqname.split()[1].split(".")[0]
            if assembly != f"GRCh{genome_build.value}":
                raise ValueError(
                    f"Expected GRCh{genome_build.value} GTF, found {assembly}"
                )
        if not seqname or seqname.startswith("#"):
            continue

        if row_fields["feature"] not in target_features:
            continue

        attribs = _parse_attribs(row_fields["attribute"])

        is_canonical = 'tag "Ensembl_canonical"' in row_fields["attribute"]

        start = int(row_fields["start"])
        end = int(row_fields["end"])
        feature = row_fields["feature"]
        strand = row_fields["strand"]

        gtf_entry = GTFEntry(
            seqname, start, end, feature, strand, attribs, is_canonical
        )

        # skip non protein coding genes
        yield gtf_entry
