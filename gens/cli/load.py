"""Commands for loading annotations, transcripts and samples to the database."""

import gzip
import logging
from os import getenv
from pathlib import Path
from typing import Iterator, TextIO

import click
from flask import json

from gens.cli.util import db as cli_db
from gens.cli.util.load_case import load_case_config
from gens.cli.util.load_helpers import (
    load_annotations_data,
    load_sample_annotation_data,
    load_sample_data,
    parse_sample_annotation_track,
)
from gens.cli.util.util import ChoiceType, resolve_existing_path
from gens.crud.annotations import (
    register_data_update,
)
from gens.crud.transcripts import create_transcripts
from gens.db.collections import (
    CHROMSIZES_COLLECTION,
    SAMPLES_COLLECTION,
    TRANSCRIPTS_COLLECTION,
)
from gens.load.chromosomes import build_chromosomes_obj, get_assembly_info
from gens.load.transcripts import (
    CanonicalTranscript,
    build_transcripts,
    parse_ensembl_canonical,
    parse_mane_transc,
)
from gens.models.annotation import TranscriptRecord
from gens.models.genomic import GenomeBuild
from gens.models.sample import SampleSex

log_level = getenv("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=logging.INFO, format="[%(asctime)s] %(levelname)s in %(module)s: %(message)s"
)
LOG = logging.getLogger(__name__)


def open_text_or_gzip(file_path: str) -> TextIO:
    """Click callback to allow reading both text and gzipped files"""
    if file_path.endswith(".gz"):
        return gzip.open(file_path, "rt", encoding="utf-8")

    return open(file_path, "r", encoding="utf-8")


@click.group()
def load() -> None:
    """Load information into Gens database"""


@load.command()
@click.option("-i", "--sample-id", type=str, required=True, help="Sample id")
@click.option(
    "-b",
    "--genome-build",
    type=ChoiceType(GenomeBuild),
    required=True,
    help="Genome build",
)
@click.option(
    "-a",
    "--baf",
    required=True,
    type=click.Path(exists=True),
    help="File or directory of annotation files to load into the database",
)
@click.option(
    "-c",
    "--coverage",
    required=True,
    type=click.Path(exists=True),
    help="File or directory of annotation files to load into the database",
)
@click.option(
    "-n",
    "--case-id",
    required=True,
    help="ID of case",
)
@click.option(
    "--display-case-id",
    required=False,
    help="Display ID of case. If specified, both this and the case ID are shown.",
)
@click.option(
    "--meta",
    "meta_files",
    type=click.Path(exists=True, path_type=Path),
    multiple=True,
    help="TSV file with sample metadata",
)
@click.option(
    "-t",
    "--sample-type",
    type=str,
    required=False,
    help="Type of the sample (for instance, tumor/normal, proband/mother/father/relative, other)",
)
@click.option(
    "--sex",
    type=ChoiceType(SampleSex),
    required=False,
    help="Sex of the sample",
)
@click.option(
    "--force",
    is_flag=True,
    help="Overwrite the sample and its metadata, and clear its annotation tracks.",
)
def sample(
    sample_id: str,
    genome_build: GenomeBuild,
    baf: Path,
    coverage: Path,
    case_id: str,
    meta_files: tuple[Path, ...],
    sample_type: str | None,
    sex: SampleSex | None,
    force: bool = False,
    display_case_id: str | None = None,
) -> None:
    """Load a sample into Gens database."""
    was_added = load_sample_data(
        sample_id=sample_id,
        genome_build=genome_build,
        baf=baf,
        coverage=coverage,
        case_id=case_id,
        display_case_id=display_case_id,
        meta_files=list(meta_files),
        sample_type=sample_type,
        sex=sex,
        force=force,
    )
    if not was_added:
        raise click.ClickException(
            f'Sample "{sample_id}" already exists in case "{case_id}" '
            f"(build {genome_build})."
        )
    click.secho("Finished adding a new sample to database ✔", fg="green")


@load.command("case")
@click.argument("config_file", type=click.Path(exists=True, path_type=Path))
@click.option("--update", is_flag=True, help="Allow loading into an existing case.")
@click.option(
    "--force",
    is_flag=True,
    help="With --update, overwrite matching samples, metadata, and annotation tracks.",
)
def case(config_file: Path, force: bool = False, update: bool = False) -> None:
    """Load a full case from YAML including samples, sample metadata and sample annotations."""
    case_config = load_case_config(config_file)
    samples = cli_db.get_cli_db().get_collection(SAMPLES_COLLECTION)
    if not update and samples.count_documents(
        {"case_id": case_config.case_id}, limit=1
    ):
        raise click.ClickException(
            f'Case "{case_config.case_id}" already exists. '
            "Use --update to load into this case, or choose a new case_id."
        )

    base_dir = config_file.parent
    skipped_samples: list[str] = []
    total_meta_file_refs = 0
    total_sample_annotations = 0

    for sample_config in case_config.samples:
        if (
            update
            and not force
            and samples.count_documents(
                {
                    "sample_id": sample_config.sample_id,
                    "case_id": case_config.case_id,
                    "genome_build": case_config.genome_build,
                },
                limit=1,
            )
        ):
            skipped_samples.append(sample_config.sample_id)
            continue

        sample_meta_file_paths = [
            resolve_existing_path(
                path,
                base_dir,
                f'Meta file for sample "{sample_config.sample_id}"',
            )
            for path in sample_config.meta_files
        ]
        # Parse all tracks before inserting the sample or clearing its old tracks.
        parsed_tracks = [
            parse_sample_annotation_track(
                sample_id=sample_config.sample_id,
                case_id=case_config.case_id,
                genome_build=case_config.genome_build,
                file=resolve_existing_path(
                    annotation.file,
                    base_dir,
                    f'Sample annotation file for "{annotation.name}"',
                ),
                name=annotation.name,
                is_tsv=annotation.format == "tsv",
            )
            for annotation in sample_config.sample_annotations
        ]

        was_loaded = load_sample_data(
            sample_id=sample_config.sample_id,
            genome_build=case_config.genome_build,
            baf=resolve_existing_path(
                sample_config.baf, base_dir, f'BAF file for "{sample_config.sample_id}"'
            ),
            coverage=resolve_existing_path(
                sample_config.coverage,
                base_dir,
                f'Coverage file for "{sample_config.sample_id}"',
            ),
            case_id=case_config.case_id,
            display_case_id=case_config.display_case_id,
            meta_files=sample_meta_file_paths,
            sample_type=sample_config.sample_type,
            sex=sample_config.sex,
            force=force,
            annotation_tracks=parsed_tracks,
        )
        if not was_loaded:
            skipped_samples.append(sample_config.sample_id)
            continue

        total_meta_file_refs += len(sample_meta_file_paths)
        click.secho(
            (
                f'Loaded sample "{sample_config.sample_id}" '
                f"with {len(sample_meta_file_paths)} meta file(s)"
            ),
            fg="cyan",
        )

        for track, _ in parsed_tracks:
            total_sample_annotations += 1
            click.secho(
                (
                    f'Loaded sample annotation "{track.name}" '
                    f'for sample "{sample_config.sample_id}"'
                ),
                fg="cyan",
            )

    summary = (
        f"{len(case_config.samples) - len(skipped_samples)} sample(s), "
        f"{total_meta_file_refs} meta file reference(s), and "
        f"{total_sample_annotations} sample annotation track(s)"
    )
    if skipped_samples:
        skipped = f'Skipped existing sample(s): {", ".join(skipped_samples)}'
        if not update:
            raise click.ClickException(
                f'Loaded {summary} for case "{case_config.case_id}". {skipped}'
            )
        click.echo(skipped)
    click.secho(
        f'Finished loading case "{case_config.case_id}" with {summary}', fg="green"
    )


@load.command("sample-annotation")
@click.option("--sample-id", required=True, help="Sample ID")
@click.option("--case-id", required=True, help="Case ID")
@click.option(
    "-b",
    "--genome-build",
    type=ChoiceType(GenomeBuild),
    required=True,
    help="Genome build",
)
@click.option("--file", required=True, type=click.Path(exists=True, path_type=Path))
@click.option("--name", required=True, help="Name of the annotation track")
@click.option("--tsv", "is_tsv", is_flag=True, help="Read the annotation file as TSV")
@click.option(
    "--force",
    is_flag=True,
    help="Overwrite existing sample annotation track without prompting",
)
def sample_annotation(
    sample_id: str,
    case_id: str,
    genome_build: GenomeBuild,
    file: Path,
    name: str,
    force: bool,
    is_tsv: bool = False,
) -> None:
    """Load a sample annotation into Gens database."""
    load_sample_annotation_data(
        sample_id=sample_id,
        case_id=case_id,
        genome_build=genome_build,
        file=file,
        name=name,
        force=force,
        is_tsv=is_tsv,
    )
    click.secho("Finished loading sample annotations ✔", fg="green")


@load.command()
@click.option(
    "-f",
    "--file",
    required=True,
    type=click.Path(exists=True, path_type=Path),
    help="File or directory of annotation files to load into the database",
)
@click.option(
    "-b",
    "--genome-build",
    type=ChoiceType(GenomeBuild),
    required=True,
    help="Genome build",
)
@click.option(
    "-t",
    "--tsv",
    "is_tsv",
    is_flag=True,
    help="Force parsing as tsv regardless of suffix.",
)
# FIXME: Make this more general to work with all file formats
@click.option(
    "-i",
    "--ignore-errors",
    "ignore_errors",
    is_flag=True,
    help="Proceed with parsing AED files even if some entries fail.",
)
def annotations(
    file: Path, genome_build: GenomeBuild, is_tsv: bool, ignore_errors: bool
) -> None:
    """Load annotations from file into the database."""
    load_annotations_data(LOG, file, genome_build, is_tsv, ignore_errors)
    click.secho("Finished loading annotations ✔", fg="green")


@load.command()
@click.option(
    "-f",
    "--file",
    required=True,
    type=click.Path(exists=True, dir_okay=False),
    help="GTF transcript file (.gtf or .gtf.gz)",
)
@click.option(
    "-b",
    "--genome-build",
    type=ChoiceType(GenomeBuild),
    required=True,
    help="Genome build",
)
@click.option(
    "-m",
    "--mane",
    type=click.Path(exists=True, dir_okay=False),
    help="MANE summary (.txt or .txt.gz). Required for GRCh38 and used only with that build.",
)
@click.option(
    "--gene-table",
    type=click.Path(exists=True, dir_okay=False),
    help=(
        "GRCh37 only. Required Ensembl core gene table (gene.txt or gene.txt.gz) "
        "listing each gene's canonical transcript. Use the same GRCh37 archive "
        "release for the GTF and both tables."
    ),
)
@click.option(
    "--transcript-table",
    type=click.Path(exists=True, dir_okay=False),
    help=(
        "GRCh37 only. Required Ensembl core transcript table (transcript.txt or transcript.txt.gz). "
        "Use with --gene-table to match canonical transcripts to the GTF by "
        "stable transcript ID and version."
    ),
)
@click.option(
    "--replace",
    is_flag=True,
    help="Replace the existing transcripts for this build without prompting.",
)
def transcripts(
    file: str,
    mane: str | None,
    genome_build: GenomeBuild,
    gene_table: str | None = None,
    transcript_table: str | None = None,
    replace: bool = False,
) -> None:
    """Load transcripts, confirming replacement before reading the reference files."""
    if genome_build == GenomeBuild.HG37:
        if mane:
            raise click.UsageError("--mane is only supported for GRCh38")
        if not (gene_table and transcript_table):
            raise click.UsageError(
                "GRCh37 requires --gene-table and --transcript-table"
            )
    elif gene_table or transcript_table:
        raise click.UsageError(
            "--gene-table and --transcript-table are only supported for GRCh37"
        )
    elif not mane:
        raise click.UsageError("GRCh38 requires --mane")

    def confirm_replace() -> bool:
        """Require an interactive answer when reloading without --replace."""
        build = f"GRCh{genome_build.value}"
        if not click.get_text_stream("stdin").isatty():
            raise click.ClickException(
                f"{build} transcripts already exist. "
                "Use --replace with the complete reference."
            )
        return click.confirm(
            "Make sure the reference is complete.\n"
            f"Replace the existing {build} transcripts?",
            default=False,
            abort=True,
        )

    def read_transcripts() -> Iterator[TranscriptRecord]:
        """Defer opening all inputs until the importer has checked for a reload."""
        canonical: set[CanonicalTranscript] = set()
        mane_info: dict[str, dict[str, str]] = {}
        if gene_table and transcript_table:
            with open_text_or_gzip(gene_table) as genes, open_text_or_gzip(
                transcript_table
            ) as core_transcripts:
                canonical = parse_ensembl_canonical(genes, core_transcripts)
        elif mane:
            with open_text_or_gzip(mane) as mane_fh:
                mane_info = parse_mane_transc(mane_fh)
        with open_text_or_gzip(file) as gtf:
            yield from build_transcripts(gtf, mane_info, genome_build, canonical)

    try:
        db = cli_db.get_cli_db([TRANSCRIPTS_COLLECTION])
        loaded_count = create_transcripts(
            read_transcripts(),
            db,
            genome_build,
            confirm_replace=None if replace else confirm_replace,
        )
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.secho(f"Finished loading {loaded_count} transcripts ✔", fg="green")


@load.command()
@click.option(
    "-b",
    "--genome-build",
    type=ChoiceType(GenomeBuild),
    required=True,
    help="Genome build",
)
@click.option(
    "-f",
    "--file",
    type=click.Path(exists=True, path_type=Path),
    required=False,
    default=None,
    help="JSON file with assembly info (optional)",
)
@click.option(
    "-t",
    "--timeout",
    type=int,
    default=10,
    help="Timeout for queries when downloading",
)
def chromosomes(genome_build: GenomeBuild, file: Path | None, timeout: int) -> None:
    """Load chromosome size information into the database."""

    db = cli_db.get_cli_db([CHROMSIZES_COLLECTION])

    # Get chromosome info from ensemble
    # If file is given, use sizes from file else download chromsizes from ebi
    if file is not None:
        LOG.info("File is provided, loading from file")
        with open_text_or_gzip(str(file)) as fh:
            assembly_info = json.load(fh)
    else:
        LOG.info("Retrieving online")
        assembly_info = get_assembly_info(genome_build, timeout=timeout)

    chrom_data = {
        elem["name"]: elem
        for elem in assembly_info["top_level_region"]
        if elem.get("coord_system") == "chromosome"
    }

    chrom_data = {chrom: chrom_data[chrom] for chrom in assembly_info["karyotype"]}

    try:
        LOG.info(f"Build chromosome object for build {genome_build}")
        chromosomes_data = build_chromosomes_obj(chrom_data, genome_build, timeout)
    except Exception as err:
        raise click.UsageError(str(err))

    # remove old entries
    res = db[CHROMSIZES_COLLECTION].delete_many({"genome_build": int(genome_build)})
    LOG.info(
        "Removed %d old entries with genome build: %s", res.deleted_count, genome_build
    )
    # insert collection
    LOG.info("Add chromosome info to database")
    db[CHROMSIZES_COLLECTION].insert_many(
        [chr.model_dump() for chr in chromosomes_data]
    )
    register_data_update(db, CHROMSIZES_COLLECTION)
    # build cytogenetic data
    click.secho("Finished updating chromosome sizes ✔", fg="green")
