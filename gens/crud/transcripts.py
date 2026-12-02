"""Transcript related CRUD functions."""

import logging
from itertools import islice
from typing import Any, Iterable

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
    *,
    replace_build: GenomeBuild | None = None,
) -> None:
    """Publish a complete transcript import, retaining records from other builds."""
    batch_size = 1000
    records = iter(transcripts)
    batch = list(islice(records, batch_size))
    if not batch:
        raise ValueError("The GTF contains no loadable transcripts")

    live = db.get_collection(TRANSCRIPTS_COLLECTION)
    stage = db.get_collection(f"{live.name}_loading")
    # Reserve the staging collection across concurrent imports of either build.
    lock_id = "transcript-import"
    try:
        stage.insert_one({"_id": lock_id})
    except DuplicateKeyError as exc:
        raise ValueError(
            f"A transcript import already owns the {stage.name} collection"
        ) from exc

    try:
        while batch:
            if replace_build is not None and any(
                tr.genome_build != replace_build for tr in batch
            ):
                raise ValueError(
                    "Transcript assembly differs from the build being replaced"
                )
            stage.insert_many([tr.model_dump() for tr in batch])
            batch = list(islice(records, batch_size))
        keep = (
            {"genome_build": {"$ne": replace_build}}
            if replace_build is not None
            else {}
        )
        with live.find(keep) as retained:
            while documents := list(islice(retained, batch_size)):
                stage.insert_many(documents)
        # MongoDB's $out swaps in the result atomically and preserves the live indexes.
        stage.aggregate([{"$match": {"_id": {"$ne": lock_id}}}, {"$out": live.name}])
        register_data_update(db, TRANSCRIPTS_COLLECTION)
    finally:
        stage.drop()
