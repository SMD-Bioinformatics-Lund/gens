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

_ENSEMBL_GENE_COLUMNS = (
    "gene_id",
    "biotype",
    "analysis_id",
    "seq_region_id",
    "seq_region_start",
    "seq_region_end",
    "seq_region_strand",
    "display_xref_id",
    "source",
    "description",
    "is_current",
    "canonical_transcript_id",
    "stable_id",
    "version",
    "created_date",
    "modified_date",
)

_ENSEMBL_TRANSCRIPT_COLUMNS = (
    "transcript_id",
    "gene_id",
    "analysis_id",
    "seq_region_id",
    "seq_region_start",
    "seq_region_end",
    "seq_region_strand",
    "display_xref_id",
    "source",
    "biotype",
    "description",
    "is_current",
    "canonical_translation_id",
    "stable_id",
    "version",
    "created_date",
    "modified_date",
)


@dataclass(frozen=True)
class CanonicalTranscript:
    """Stable Ensembl identifiers used to match a canonical transcript in the GTF."""

    gene_id: str
    transcript_id: str
    transcript_version: str


def _read_ensembl_core_rows(
    table: Iterable[str], columns: tuple[str, ...], table_name: str
) -> Generator[dict[str, str], None, None]:
    r"""Read named fields from a headerless, tab-separated Ensembl core table.

    The supplied columns name the fields in dump order. Older Ensembl layouts
    add a status column immediately before description. The row's field count
    selects the layout, and all values are returned as strings.

    The example uses a shortened column list to show both layouts.

    >>> columns = ("gene_id", "description")
    >>> rows = ["42\tExample gene", "42\tKNOWN\tExample gene"]
    >>> for row in _read_ensembl_core_rows(rows, columns, "gene"):
    ...     print(row)
    {'gene_id': '42', 'description': 'Example gene'}
    {'gene_id': '42', 'status': 'KNOWN', 'description': 'Example gene'}
    """
    description_index = columns.index("description")
    columns_with_status = (
        *columns[:description_index],
        "status",
        *columns[description_index:],
    )
    columns_by_count = {
        len(columns): columns,
        len(columns_with_status): columns_with_status,
    }
    for fields in csv.reader(table, delimiter="\t", quoting=csv.QUOTE_NONE):
        field_count = len(fields)
        row_columns = columns_by_count.get(field_count)
        if row_columns is None:
            expected_counts = " or ".join(map(str, columns_by_count))
            raise ValueError(
                f"Invalid Ensembl core {table_name} table row. "
                f"Expected {expected_counts} columns, found {field_count}."
            )
        yield dict(zip(row_columns, fields))


def parse_ensembl_canonical(
    gene_table: Iterable[str], transcript_table: Iterable[str]
) -> set[CanonicalTranscript]:
    """Parse canonical transcripts from a matching pair of Ensembl dumps of gene and transcripts tables."""
    genes_by_canonical_id: dict[str, tuple[str, str]] = {}
    for gene_row in _read_ensembl_core_rows(gene_table, _ENSEMBL_GENE_COLUMNS, "gene"):
        canonical_id = gene_row["canonical_transcript_id"]
        # A MySQL NULL (\N) or a zero ID means there is no canonical transcript.
        if canonical_id not in (r"\N", "0"):
            genes_by_canonical_id[canonical_id] = (
                gene_row["gene_id"],
                gene_row["stable_id"],
            )

    canonical: set[CanonicalTranscript] = set()
    for transcript_row in _read_ensembl_core_rows(
        transcript_table, _ENSEMBL_TRANSCRIPT_COLUMNS, "transcript"
    ):
        transcript_id = transcript_row["transcript_id"]
        gene = genes_by_canonical_id.pop(transcript_id, None)
        if gene is None:
            continue
        canonical_gene_id, gene_stable_id = gene
        transcript_gene_id = transcript_row["gene_id"]
        if transcript_gene_id != canonical_gene_id:
            raise ValueError(
                f"Ensembl gene {canonical_gene_id} lists transcript {transcript_id} "
                f"as canonical. The transcript table assigns it to gene {transcript_gene_id}."
            )
        canonical.add(
            CanonicalTranscript(
                gene_id=gene_stable_id,
                transcript_id=transcript_row["stable_id"],
                transcript_version=transcript_row["version"],
            )
        )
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
    mane_info: dict[str, dict[str, str]],
    genome_build: GenomeBuild,
    canonical_transcripts: set[CanonicalTranscript],
) -> Iterable[TranscriptRecord]:
    """Build transcript records from the GTF and the parsed annotation lookups."""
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
                selection_info: dict[str, str] = mane_info.get(transcript_id, {})

                is_canonical = genome_build == GenomeBuild.HG38 and transc.is_canonical
                if not is_canonical:
                    transcript_key = CanonicalTranscript(
                        gene_id=transc.attribs.get("gene_id", ""),
                        transcript_id=transcript_id,
                        transcript_version=transc.attribs.get("transcript_version", ""),
                    )
                    is_canonical = transcript_key in canonical_transcripts
                if not selection_info and is_canonical:
                    selection_info = {"selection_status": ENSEMBL_CANONICAL}

                if transc.attribs.get("gene_name") is None:
                    skipped_no_gene_name += 1
                    continue

                try:
                    transcript_entry = make_transcript_entry(
                        transcript_id, selection_info, transc, genome_build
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
    selection_info: dict[str, str],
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
            "mane": selection_info.get("selection_status"),
            "hgnc_id": selection_info.get("hgnc_id"),
            "refseq_id": selection_info.get("refseq_id"),
            "features": [],
        }
    )


def parse_mane_transc(mane_file: Iterable[str]) -> dict[str, dict[str, str]]:
    """Index the MANE summary by Ensembl transcript ID."""
    mane_info: dict[str, dict[str, str]] = {}
    LOG.info("parsing mane transcripts")
    creader = csv.DictReader(mane_file, delimiter="\t")
    required_columns = {"Ensembl_nuc", "HGNC_ID", "RefSeq_nuc", "MANE_status"}
    if not required_columns.issubset(creader.fieldnames or []):
        raise ValueError("Invalid MANE summary header")
    for row in creader:
        ensemble_nuc = row["Ensembl_nuc"].split(".")[0]
        mane_info[ensemble_nuc] = {
            "hgnc_id": row["HGNC_ID"].replace("HGNC:", ""),
            "refseq_id": row["RefSeq_nuc"],
            "selection_status": row["MANE_status"],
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
