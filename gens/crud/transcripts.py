"""Transcript related CRUD functions."""

import logging
from itertools import islice
from typing import Any, Callable, Iterable, Iterator

from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from gens.crud.annotations import register_data_update
from gens.db.collections import TRANSCRIPTS_COLLECTION
from gens.models.annotation import (
    ExonFeature,
    SimplifiedTranscriptInfo,
    TranscriptRecord,
    UtrFeature,
)
from gens.models.base import PydanticObjectId
from gens.models.genomic import GenomeBuild, GenomicRegion

from .utils import query_genomic_region

LOG = logging.getLogger(__name__)


def _format_features(features: list[dict[str, Any]]) -> list[ExonFeature | UtrFeature]:
    """Format a transcript features to simplified models."""

    formatted: list[ExonFeature | UtrFeature] = []
    for feat in features:
        start = int(feat["start"])
        end = int(feat["end"])
        if feat["feature"] == "exon":
            formatted.append(
                ExonFeature(
                    feature="exon",
                    exon_number=int(feat["exon_number"]),
                    start=start,
                    end=end,
                )
            )
        else:
            formatted.append(UtrFeature(feature=feat["feature"], start=start, end=end))

    return formatted


def get_transcripts(
    region: GenomicRegion,
    genome_build: GenomeBuild,
    db: Database[Any],
) -> list[SimplifiedTranscriptInfo]:
    """Get transcript information from the database."""
    # build base query
    if region.start is None or region.end is None:
        raise ValueError("Start and end coordinates must be set.")

    query: dict[str, Any] = {
        "chrom": region.chromosome,
        "genome_build": genome_build,
        **query_genomic_region(region.start, region.end),
    }
    # build sort order
    sort_order: list[tuple[str, int]] = [("start", 1)]

    projection: dict[str, bool] = {
        "gene_name": True,
        "start": True,
        "end": True,
        "mane": True,
        "strand": True,
        "transcript_biotype": True,
        "features": True,
    }
    cursor = db.get_collection(TRANSCRIPTS_COLLECTION).find(
        query, projection, sort=sort_order
    )
    transcripts = []
    for doc in cursor:
        tr = SimplifiedTranscriptInfo.model_validate(
            {
                "record_id": doc["_id"],
                "name": doc["gene_name"],
                "start": doc["start"],
                "end": doc["end"],
                "type": doc["mane"] if doc["mane"] is not None else "non-mane",
                "strand": doc["strand"],
                "is_protein_coding": doc["transcript_biotype"] == "protein_coding",
                "features": _format_features(doc["features"]),
            }
        )
        transcripts.append(tr)
    return transcripts


def get_transcript(
    transcript_id: PydanticObjectId, db: Database[Any]
) -> TranscriptRecord | None:
    """Get transcript with id."""
    resp = db.get_collection(TRANSCRIPTS_COLLECTION).find_one({"_id": transcript_id})
    if resp is not None:
        return TranscriptRecord.model_validate(resp)
    return None


def get_simplified_transcripts_by_gene_symbol(
    gene_symbol: str, genome_build: GenomeBuild, db: Database[Any], only_mane: bool
) -> list[SimplifiedTranscriptInfo]:
    cursor = db.get_collection(TRANSCRIPTS_COLLECTION).find(
        {"gene_name": gene_symbol, "genome_build": genome_build},
        sort=[("chrom", 1), ("start", 1)],
        allow_disk_use=True,
    )

    return_transcripts = []
    for doc in cursor:
        if only_mane and not doc["mane"]:
            continue
        simple_tr = SimplifiedTranscriptInfo.model_validate(
            {
                "record_id": doc["_id"],
                "name": doc["gene_name"],
                "chrom": doc["chrom"],
                "start": doc["start"],
                "end": doc["end"],
                "type": doc["mane"] if doc["mane"] is not None else "non-mane",
                "strand": doc["strand"],
                "is_protein_coding": doc["transcript_biotype"] == "protein_coding",
                "features": _format_features(doc["features"]),
            }
        )
        return_transcripts.append(simple_tr)

    return return_transcripts


def create_transcripts(
    transcripts: Iterable[TranscriptRecord],
    db: Database[Any],
    genome_build: GenomeBuild,
    *,
    confirm_replace: Callable[[], bool] | None = None,
) -> None:
    """Reload the selected build's transcript reference.

    The confirmation callback runs under the import lock before deleting
    existing transcripts. A missing callback means replacement is preapproved.
    """
    incoming = list(transcripts)
    if not incoming:
        raise ValueError("The GTF contains no loadable transcripts")
    if any(record.genome_build != genome_build for record in incoming):
        raise ValueError("Transcript assembly differs from the build being replaced")

    live = db.get_collection(TRANSCRIPTS_COLLECTION)
    lock = db.get_collection(f"{live.name}_loading")
    # Keep concurrent imports from interleaving with a reload.
    lock_id = "transcript-import"
    try:
        lock.insert_one({"_id": lock_id})
    except DuplicateKeyError as exc:
        raise ValueError(
            f"A transcript import already owns the {lock.name} collection"
        ) from exc

    try:
        build_filter = {"genome_build": genome_build}
        if (
            confirm_replace is not None
            and live.find_one(build_filter, {"_id": 1}) is not None
            and not confirm_replace()
        ):
            raise ValueError(f"GRCh{genome_build.value} transcript replacement cancelled")

        live.delete_many(build_filter)
        try:
            documents: Iterator[dict[str, Any]] = (
                record.model_dump() for record in incoming
            )
            while batch := list(islice(documents, 1000)):
                live.insert_many(batch)
            register_data_update(db, TRANSCRIPTS_COLLECTION)
        except (Exception, KeyboardInterrupt):
            # Clear any partial reload while this import still holds the lock.
            live.delete_many(build_filter)
            raise
    finally:
        lock.drop()
