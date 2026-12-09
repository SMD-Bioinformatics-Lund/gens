"""Helpers for CLI load commands."""

from collections.abc import Sequence
from logging import Logger
from pathlib import Path

import click
from pymongo.database import Database

from gens.cli.util import db as cli_db
from gens.cli.util.annotations import parse_raw_records, upsert_annotation_track
from gens.cli.util.util import normalize_sample_type
from gens.crud.annotations import (
    create_annotations_for_track,
    delete_annotation_track,
    delete_annotations_for_track,
    register_data_update,
    update_annotation_track,
)
from gens.crud.sample_annotations import (
    create_sample_annotation_track,
    create_sample_annotations_for_track,
    delete_sample_annotations_for_track,
    delete_sample_annotation_tracks_for_sample,
    get_sample_annotation_track,
)
from gens.crud.samples import create_sample, update_sample
from gens.db.collections import (
    ANNOTATIONS_COLLECTION,
    SAMPLE_ANNOTATION_TRACKS_COLLECTION,
    SAMPLE_ANNOTATIONS_COLLECTION,
    SAMPLES_COLLECTION,
)
from gens.load.annotations import fmt_bed_to_annotation, parse_bed_file, parse_tsv_file
from gens.load.meta import parse_meta_file
from gens.models.base import PydanticObjectId
from gens.models.genomic import GenomeBuild
from gens.models.sample import SampleInfo, SampleSex
from gens.models.sample_annotation import SampleAnnotationRecord, SampleAnnotationTrack


def load_sample_data(
    sample_id: str,
    genome_build: GenomeBuild,
    baf: Path,
    coverage: Path,
    case_id: str,
    meta_files: list[Path],
    sample_type: str | None,
    sex: SampleSex | None,
    force: bool = False,
    display_case_id: str | None = None,
    *,
    annotation_tracks: Sequence[
        tuple[SampleAnnotationTrack, list[SampleAnnotationRecord]]
    ] = (),
) -> bool:
    """Save a sample and its parsed tracks, returning False for a duplicate insert."""
    collections = [SAMPLES_COLLECTION]
    if annotation_tracks:
        collections.extend(
            [SAMPLE_ANNOTATION_TRACKS_COLLECTION, SAMPLE_ANNOTATIONS_COLLECTION]
        )
    db = cli_db.get_cli_db(collections)

    baf_file = Path(baf).resolve()
    coverage_file = Path(coverage).resolve()

    sample_obj = SampleInfo.model_validate(
        {
            "sample_id": sample_id,
            "case_id": case_id,
            "display_case_id": display_case_id,
            "genome_build": genome_build,
            "baf_file": baf_file,
            "coverage_file": coverage_file,
            "sample_type": normalize_sample_type(sample_type) if sample_type else None,
            "sex": sex,
            "meta": [parse_meta_file(path) for path in meta_files],
        }
    )

    if force:
        overwritten = update_sample(db, sample_obj)
        # An overwrite replaces the full track set, even with no replacements.
        if overwritten:
            delete_sample_annotation_tracks_for_sample(
                genome_build=sample_obj.genome_build,
                db=db,
                sample_id=sample_id,
                case_id=case_id,
            )
    elif not create_sample(db, sample_obj):
        return False

    for track, annotations in annotation_tracks:
        save_sample_annotation_track(db, track, annotations, force=force)
    return True


def load_sample_annotation_data(
    sample_id: str,
    case_id: str,
    genome_build: GenomeBuild,
    file: Path,
    name: str,
    force: bool,
    is_tsv: bool = False,
) -> None:
    db = cli_db.get_cli_db(
        [SAMPLE_ANNOTATION_TRACKS_COLLECTION, SAMPLE_ANNOTATIONS_COLLECTION]
    )

    track, annotations = parse_sample_annotation_track(
        sample_id,
        case_id,
        genome_build,
        file,
        name,
        is_tsv,
    )
    save_sample_annotation_track(db, track, annotations, force=force)


def parse_sample_annotation_track(
    sample_id: str,
    case_id: str,
    genome_build: GenomeBuild,
    file: Path,
    name: str,
    is_tsv: bool,
) -> tuple[SampleAnnotationTrack, list[SampleAnnotationRecord]]:
    """Read a BED or TSV file and return the track details and parsed intervals.

    Assign a new track ID to the intervals and raise a Click error for an empty
    track. The caller can finish parsing all tracks before writing to the database.
    """
    track = SampleAnnotationTrack(
        sample_id=sample_id,
        case_id=case_id,
        name=name,
        description="",
        genome_build=genome_build,
    )
    track_id = PydanticObjectId()

    if is_tsv:
        records = parse_tsv_file(file)
    else:
        records = (
            fmt_bed_to_annotation(rec, track_id, genome_build).model_dump()
            for rec in parse_bed_file(file)
        )

    annotations = [
        SampleAnnotationRecord.model_validate(
            {
                **rec,
                "track_id": track_id,
                "genome_build": genome_build,
                "sample_id": sample_id,
                "case_id": case_id,
            }
        )
        for rec in records
    ]
    if not annotations:
        raise click.ClickException("The sample annotation file contains no intervals")
    return track, annotations


def save_sample_annotation_track(
    db: Database,
    track: SampleAnnotationTrack,
    annotations: list[SampleAnnotationRecord],
    *,
    force: bool,
) -> None:
    """Save parsed intervals to a new or existing sample annotation track.

    Require the sample to exist for the given case and genome build.
    When the track name matches within the sample, case, and genome build, keep
    the existing track ID and replace its intervals. Prompt before replacing
    intervals unless force is set.
    """
    samples = db.get_collection(SAMPLES_COLLECTION)
    if not samples.count_documents(
        {
            "sample_id": track.sample_id,
            "case_id": track.case_id,
            "genome_build": track.genome_build,
        },
        limit=1,
    ):
        raise click.ClickException(
            f'Sample "{track.sample_id}" does not exist in case "{track.case_id}" '
            f"(build {track.genome_build}). Load the sample before adding annotations."
        )

    existing = get_sample_annotation_track(
        genome_build=track.genome_build,
        db=db,
        sample_id=track.sample_id,
        case_id=track.case_id,
        name=track.name,
    )
    if existing is None:
        create_sample_annotation_track(track, db, track_id=annotations[0].track_id)
    else:
        if not force:
            click.confirm(
                "A sample annotation track with this name already exists for "
                f"{track.sample_id}/{track.case_id} ({track.genome_build}). Overwrite it?",
                abort=True,
            )
        for annotation in annotations:
            annotation.track_id = existing.track_id
        delete_sample_annotations_for_track(existing.track_id, db)
    create_sample_annotations_for_track(annotations, db)


def load_annotations_data(
    logger: Logger,
    file: Path,
    genome_build: GenomeBuild,
    is_tsv: bool,
    ignore_errors: bool,
) -> None:
    db = cli_db.get_cli_db([ANNOTATIONS_COLLECTION])

    files = file.glob("*") if file.is_dir() else [file]

    for annot_file in files:
        if annot_file.suffix not in [".bed", ".aed", ".tsv"]:
            continue
        logger.info("Processing %s", annot_file)

        track_result = upsert_annotation_track(db, annot_file, genome_build)
        file_format = annot_file.suffix[1:]

        try:
            parse_recs_res = parse_raw_records(
                file_format,
                is_tsv,
                annot_file,
                ignore_errors,
                track_result,
                genome_build,
            )
        except ValueError as err:
            click.secho(
                f"An error occured when creating loading annotation: {err}",
                fg="red",
            )
            raise click.Abort() from err

        if len(parse_recs_res.file_meta) > 0:
            logger.debug("Updating existing annotation track with metadata from file.")
            update_annotation_track(
                track_id=track_result.track_id,
                metadata=parse_recs_res.file_meta,
                db=db,
            )

        if len(parse_recs_res.records) == 0:
            delete_annotation_track(track_result.track_id, db)
            raise ValueError(
                "Something went wrong parsing the annotations file, no valid annotations found."
            )

        if track_result.track_in_db is not None:
            logger.info("Removing old entries from the database")
            if not delete_annotations_for_track(track_result.track_id, db):
                logger.info("No annotations were removed from the database")

        logger.info("Load annotations in the database")
        create_annotations_for_track(parse_recs_res.records, db)
        register_data_update(db, ANNOTATIONS_COLLECTION, annot_file.stem)
