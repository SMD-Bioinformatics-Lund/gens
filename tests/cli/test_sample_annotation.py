import asyncio
from pathlib import Path
from types import ModuleType

import mongomock
import pytest
from click import ClickException
from click.testing import CliRunner
from pydantic import ValidationError

from gens.db.collections import (
    SAMPLE_ANNOTATION_TRACKS_COLLECTION,
    SAMPLE_ANNOTATIONS_COLLECTION,
    SAMPLES_COLLECTION,
)
from gens.models.genomic import GenomeBuild
from gens.models.sample_annotation import SampleAnnotationTrack
from gens.routes.sample_annotations import get_sample_annotation_record_route


def _write_bed(path: Path, start: int, end: int) -> None:
    bed_line = "\t".join(
        ["1", str(start), str(end), "rec", "0", "+", ".", ".", "rgb(0,0,255)"]
    )
    path.write_text(bed_line)


@pytest.fixture
def existing_sample(db: mongomock.Database) -> None:
    """Provide the sample used by standalone annotation upload tests."""
    db[SAMPLES_COLLECTION].insert_one(
        {"sample_id": "sample1", "case_id": "caseA", "genome_build": 38}
    )


@pytest.mark.parametrize("existing", [None, ("caseB", 38), ("caseA", 37)])
def test_load_sample_annotation_requires_matching_sample(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
    existing: tuple[str, int] | None,
) -> None:
    """Require the sample in the requested case and build, including with force."""
    if existing is not None:
        case_id, genome_build = existing
        db[SAMPLES_COLLECTION].insert_one(
            {"sample_id": "sample1", "case_id": case_id, "genome_build": genome_build}
        )
    bed_file = tmp_path / "track.bed"
    _write_bed(bed_file, 0, 10)

    result = CliRunner().invoke(
        cli_load.sample_annotation,
        [
            "--sample-id",
            "sample1",
            "--case-id",
            "caseA",
            "--genome-build",
            "38",
            "--file",
            str(bed_file),
            "--name",
            "trackA",
            "--force",
        ],
    )

    assert result.exit_code == 1
    assert 'Sample "sample1" does not exist in case "caseA" (build 38)' in result.output
    assert db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].count_documents({}) == 0
    assert db[SAMPLE_ANNOTATIONS_COLLECTION].count_documents({}) == 0


@pytest.mark.usefixtures("existing_sample")
def test_load_sample_annotation_creates_documents(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
) -> None:

    bed_file = tmp_path / "track.tsv"
    _write_bed(bed_file, 0, 10)

    cli_load.sample_annotation.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(38),
        file=bed_file,
        name="trackA",
        force=False,
    )

    track_coll = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    annot_coll = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)

    assert track_coll.count_documents({}) == 1
    assert annot_coll.count_documents({}) == 1

    rec = annot_coll.find_one({})
    assert rec is not None
    assert rec["sample_id"] == "sample1"
    assert rec["case_id"] == "caseA"
    assert rec["chrom"] == "1"
    assert rec["start"] == 1
    assert rec["end"] == 10


@pytest.mark.usefixtures("existing_sample")
def test_load_sample_annotation_tsv_preserves_interval_comments(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
) -> None:
    tsv_file = tmp_path / "track.tsv"
    tsv_file.write_text(
        "chromosome\tstart\tend\tname\tcolor\tcomments\n"
        "chr1\t10\t20\tUPD\t.\tCandidate interval; Review pending;  \n"
        "ChrX\t20\t30\tOther\t\t\n"
    )

    result = CliRunner().invoke(
        cli_load.sample_annotation,
        [
            "--sample-id",
            "sample1",
            "--case-id",
            "caseA",
            "--genome-build",
            "38",
            "--file",
            str(tsv_file),
            "--name",
            "UPD",
            "--tsv",
        ],
    )
    assert result.exit_code == 0, result.output

    annotations = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)
    record = annotations.find_one({"name": "UPD"})
    assert record is not None
    assert record["chrom"] == "1"
    assert record["color"] == [128, 128, 128]
    details = asyncio.run(get_sample_annotation_record_route(record["_id"], db))
    assert (details.start, details.end) == (11, 20)
    assert [comment.comment for comment in details.comments] == [
        "Candidate interval",
        "Review pending",
    ]
    other = annotations.find_one({"name": "Other"})
    assert other is not None
    assert other["chrom"] == "X"
    assert other["color"] == [128, 128, 128]
    assert other["comments"] == []


@pytest.mark.usefixtures("existing_sample")
@pytest.mark.parametrize(
    ("rows", "error"),
    [
        ("", ClickException),
        ("1\t10\t20\t.\n1\t20\t30\tinvalid\n", ValueError),
        ("1\t10\t20\t.\nchr99\t20\t30\t.\n", ValidationError),
    ],
)
def test_load_sample_annotation_rejects_bad_tsv_before_creating_track(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
    rows: str,
    error: type[Exception],
) -> None:
    tsv_file = tmp_path / "track.tsv"
    tsv_file.write_text("chromosome\tstart\tend\tcolor\n" + rows)

    with pytest.raises(error):
        cli_load.sample_annotation.callback(
            sample_id="sample1",
            case_id="caseA",
            genome_build=GenomeBuild(38),
            file=tsv_file,
            name="trackA",
            force=False,
            is_tsv=True,
        )

    tracks = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    assert tracks.count_documents({}) == 0
    assert db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION).count_documents({}) == 0


@pytest.mark.usefixtures("existing_sample")
def test_load_sample_annotation_updates_existing(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
) -> None:

    bed1 = tmp_path / "t1.bed"
    _write_bed(bed1, 0, 10)
    cli_load.sample_annotation.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(38),
        file=bed1,
        name="trackA",
        force=False,
    )

    track_coll = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    annot_coll = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)
    first_track = track_coll.find_one({})

    assert first_track is not None

    bed2 = tmp_path / "t2.bed"
    _write_bed(bed2, 100, 200)
    cli_load.sample_annotation.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(38),
        file=bed2,
        name="trackA",
        force=True,
    )

    assert track_coll.count_documents({}) == 1
    updated_track = track_coll.find_one({})
    assert updated_track is not None
    assert updated_track["_id"] == first_track["_id"]

    assert annot_coll.count_documents({}) == 1
    updated_annot = annot_coll.find_one({})
    assert updated_annot is not None
    assert updated_annot["start"] == 101
    assert updated_annot["end"] == 200
    assert updated_annot["track_id"] == first_track["_id"]


def test_update_sample_annotation_track_modifies_collection(
    db: mongomock.Database,
) -> None:
    import importlib

    load_mod = importlib.import_module("gens.crud.sample_annotations")

    track_obj = _build_track()
    coll = db.get_collection(load_mod.SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    coll.insert_one({"_id": "tid", **track_obj.model_dump()})

    load_mod.update_sample_annotation_track("tid", db, description="new")

    doc = coll.find_one({"_id": "tid"})
    assert doc is not None
    assert doc["description"] == "new"


def test_delete_sample_annotation_track_removes_document(
    db: mongomock.Database,
) -> None:
    import importlib

    load_mod = importlib.import_module("gens.crud.sample_annotations")

    track_obj = _build_track()
    coll = db.get_collection(load_mod.SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    coll.insert_one({"_id": "tid", **track_obj.model_dump()})

    load_mod.delete_sample_annotation_track("tid", db)
    assert coll.find_one({"_id": "tid"}) is None
    assert coll.find_one({"_id": "tid"}) is None


def test_delete_sample_annotation_cli_removes_documents(
    cli_delete: ModuleType,
    db: mongomock.Database,
) -> None:
    track = _build_track()
    tracks = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    annots = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)
    res = tracks.insert_one(track.model_dump())
    annots.insert_one(
        {
            "track_id": res.inserted_id,
            "sample_id": track.sample_id,
            "case_id": track.case_id,
            "chrom": "1",
            "start": 1,
            "end": 10,
            "name": "rec",
            "color": [0, 0, 0],
        }
    )

    cli_delete.sample_annotation.callback(
        sample_id=track.sample_id,
        case_id=track.case_id,
        genome_build=track.genome_build,
        name=track.name,
    )

    assert tracks.count_documents({}) == 0


def _build_track() -> SampleAnnotationTrack:
    from gens.models.sample_annotation import SampleAnnotationTrack

    return SampleAnnotationTrack(
        sample_id="sample1",
        case_id="caseA",
        name="track1",
        description="",
        genome_build=GenomeBuild(38),
    )
