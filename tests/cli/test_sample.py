import gzip
import logging
from datetime import datetime, timezone
from pathlib import Path
from types import ModuleType
from typing import Any

import click
import mongomock
import pytest
from click.testing import CliRunner

from gens.crud.samples import update_sample
from gens.db.collections import (
    SAMPLE_ANNOTATION_TRACKS_COLLECTION,
    SAMPLE_ANNOTATIONS_COLLECTION,
    SAMPLES_COLLECTION,
)
from gens.models.genomic import GenomeBuild
from gens.models.sample import MetaEntry, MetaValue, SampleInfo, SampleSex
from gens.models.sample_annotation import SampleAnnotationTrack

LOG = logging.getLogger(__name__)


def write_sample_track(file_path: Path) -> Path:
    with gzip.open(file_path, "wt", encoding="utf-8") as fh:
        fh.write("0_1\t0\t1\t0.1\n")
    return file_path


@pytest.fixture(autouse=True)
def ensure_indexes(db: mongomock.Database):
    coll = db.get_collection(SAMPLES_COLLECTION)
    coll.create_index(
        [("sample_id", 1), ("case_id", 1), ("genome_build", 1)], unique=True
    )


def test_load_sample_cli(
    cli_load: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
):
    baf_file = write_sample_track(tmp_path / "baf.gz")
    cov_file = write_sample_track(tmp_path / "cov.gz")
    meta_file_simple = tmp_path / "meta_simple.tsv"
    meta_file_simple.write_text("type\tvalue\nA\t1\n")
    meta_file_complex = tmp_path / "meta_complex.tsv"
    meta_file_complex.write_text(
        "chrom\ttype\tvalue\n"
        "chr1\tavg_cov\t23.4\n"
        "chr1\tavg_roh\t0.2\n"
        "chr2\tavg_cov\t22.1\n"
        "chr2\tavg_roh\t0.12\n"
    )

    cli_load.sample.callback(
        sample_id="sample1",
        genome_build=38,
        baf=baf_file,
        coverage=cov_file,
        case_id="case1",
        display_case_id="case1-display",
        meta_files=[meta_file_simple, meta_file_complex],
        sample_type="proband",
        sex="M",
    )

    coll = db.get_collection(SAMPLES_COLLECTION)
    assert coll.count_documents({}) == 1
    doc = coll.find_one({})
    assert doc is not None
    assert doc["sample_id"] == "sample1"
    assert doc["case_id"] == "case1"
    assert doc["display_case_id"] == "case1-display"
    assert doc["genome_build"] == 38
    assert Path(doc["baf_file"]) == baf_file
    assert Path(doc["coverage_file"]) == cov_file
    assert doc["sample_type"] == "proband"
    assert len(doc["meta"]) == 2

    assert doc["meta"][0]["file_name"] == "meta_simple.tsv"
    assert doc["meta"][0]["row_name_header"] is None
    assert len(doc["meta"][0]["data"]) == 1
    assert doc["meta"][0]["data"][0] == {
        "type": "A",
        "value": "1",
        "row_name": None,
        "color": "rgb(0,0,0)",
    }

    assert doc["meta"][1]["file_name"] == "meta_complex.tsv"
    assert doc["meta"][1]["row_name_header"] == "chrom"
    assert len(doc["meta"][1]["data"]) == 4
    assert doc["meta"][1]["data"][0] == {
        "type": "avg_cov",
        "value": "23.4",
        "row_name": "chr1",
        "color": "rgb(0,0,0)",
    }


def test_delete_sample_metadata_cli_removes_all_entries(
    cli_delete: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
) -> None:
    sample_file = write_sample_track(tmp_path / "sample.gz")
    sample_obj = SampleInfo(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        baf_file=sample_file,
        coverage_file=sample_file,
        sample_type=None,
        sex=None,
        meta=[
            MetaEntry(
                id="meta1", file_name="meta.tsv", data=[MetaValue(type="a", value="1")]
            ),
            MetaEntry(
                id="meta2", file_name="other.tsv", data=[MetaValue(type="b", value="2")]
            ),
        ],
    )
    update_sample(db, sample_obj)

    cli_delete.sample_meta.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        meta_id=None,
        file_name=None,
        force=True,
    )

    doc = db.get_collection(SAMPLES_COLLECTION).find_one({"sample_id": "sample1"})
    assert doc is not None
    assert doc["meta"] == []


def test_delete_sample_metadata_cli_filters_by_id(
    cli_delete: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
) -> None:
    sample_file = write_sample_track(tmp_path / "sample.gz")
    sample_obj = SampleInfo(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        baf_file=sample_file,
        coverage_file=sample_file,
        sample_type=None,
        sex=None,
        meta=[
            MetaEntry(
                id="meta1", file_name="meta.tsv", data=[MetaValue(type="a", value="1")]
            ),
            MetaEntry(
                id="meta2", file_name="other.tsv", data=[MetaValue(type="b", value="2")]
            ),
        ],
    )
    update_sample(db, sample_obj)

    cli_delete.sample_meta.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        meta_id="meta1",
        file_name=None,
        force=True,
    )

    doc = db.get_collection(SAMPLES_COLLECTION).find_one({"sample_id": "sample1"})
    assert doc is not None
    assert len(doc["meta"]) == 1
    assert doc["meta"][0]["id"] == "meta2"


@pytest.mark.parametrize("with_meta", [False, True])
def test_duplicate_sample_load_exits_nonzero(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
    with_meta: bool,
):
    baf_file = write_sample_track(tmp_path / "baf.gz")
    cov_file = write_sample_track(tmp_path / "cov.gz")
    meta_file = tmp_path / "meta.tsv"
    meta_file.write_text("type\tvalue\nA\t1\n")

    sample_coll = db.get_collection(SAMPLES_COLLECTION)

    cli_load.sample.callback(
        sample_id="sample1",
        genome_build="38",
        baf=baf_file,
        coverage=cov_file,
        case_id="case1",
        meta_files=[meta_file],
        sample_type="proband",
        sex="M",
    )

    assert sample_coll.count_documents({}) == 1
    rec = sample_coll.find_one()

    assert rec is not None
    assert rec["genome_build"] == 38

    args = ["-i", "sample1", "-n", "case1", "-b", "38", "--sex", "F"]
    args.extend(["-a", str(baf_file), "-c", str(cov_file), "-t", "relative"])
    if with_meta:
        args.extend(["--meta", str(meta_file)])
    result = CliRunner().invoke(cli_load.sample, args)

    assert result.exit_code == 1
    assert 'Sample "sample1" already exists' in result.output
    assert sample_coll.count_documents({}) == 1
    rec = sample_coll.find_one({"sample_id": "sample1", "case_id": "case1"})
    assert rec is not None
    assert rec["sample_type"] == "proband"
    assert rec["sex"] == "M"


def test_load_sample_cli_force_overwrites_without_prompt(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    baf_file = write_sample_track(tmp_path / "baf.gz")
    cov_file = write_sample_track(tmp_path / "cov.gz")
    meta_file = tmp_path / "meta.tsv"
    meta_file.write_text("type\tvalue\nA\t1\n")

    cli_load.sample.callback(
        sample_id="sample1",
        genome_build="38",
        baf=baf_file,
        coverage=cov_file,
        case_id="case1",
        meta_files=[meta_file],
        sample_type="proband",
        sex="M",
    )
    annotation_file = tmp_path / "old.bed"
    annotation_file.write_text("1\t10\t20\told\t0\t+\t.\t.\trgb(0,0,255)\n")
    cli_load.sample_annotation.callback(
        sample_id="sample1",
        case_id="case1",
        genome_build=GenomeBuild(38),
        file=annotation_file,
        name="old",
        force=False,
    )

    def _confirm_should_not_be_called(*args: Any, **kwargs: Any) -> bool:
        raise AssertionError("click.confirm should not be called when force=True")

    monkeypatch.setattr(click, "confirm", _confirm_should_not_be_called)

    cli_load.sample.callback(
        sample_id="sample1",
        genome_build="38",
        baf=baf_file,
        coverage=cov_file,
        case_id="case1",
        meta_files=[meta_file],
        sample_type="relative",
        sex="F",
        force=True,
    )

    sample_coll = db.get_collection(SAMPLES_COLLECTION)
    assert sample_coll.count_documents({}) == 1
    rec = sample_coll.find_one(
        {"sample_id": "sample1", "case_id": "case1", "genome_build": 38}
    )
    assert rec is not None
    assert rec["sample_type"] == "relative"
    assert rec["sex"] == "F"
    assert db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].count_documents({}) == 0
    assert db[SAMPLE_ANNOTATIONS_COLLECTION].count_documents({}) == 0


def test_load_sample_cli_without_display_case_id(
    cli_load: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
) -> None:
    baf_file = write_sample_track(tmp_path / "baf_no_display.gz")
    cov_file = write_sample_track(tmp_path / "cov_no_display.gz")

    cli_load.sample.callback(
        sample_id="sample-no-display",
        genome_build=38,
        baf=baf_file,
        coverage=cov_file,
        case_id="case-no-display",
        meta_files=[],
        sample_type="proband",
        sex="M",
    )

    doc = db.get_collection(SAMPLES_COLLECTION).find_one(
        {"sample_id": "sample-no-display", "case_id": "case-no-display"}
    )
    assert doc is not None
    assert doc.get("display_case_id") is None


@pytest.mark.parametrize("alias,expected", [("T", "tumor"), ("N", "normal")])
def test_load_sample_cli_accepts_aliases(
    cli_load: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
    alias: str,
    expected: str,
) -> None:
    baf_file = write_sample_track(tmp_path / "baf.gz")
    cov_file = write_sample_track(tmp_path / "cov.gz")

    cli_load.sample.callback(
        sample_id=f"sample-{alias}",
        genome_build=38,
        baf=baf_file,
        coverage=cov_file,
        case_id=f"case-{alias}",
        meta_files=[],
        sample_type=alias,
        sex=None,
    )

    doc = db.get_collection(SAMPLES_COLLECTION).find_one(
        {"sample_id": f"sample-{alias}"}
    )
    assert doc is not None
    assert doc["sample_type"] == expected


def test_delete_sample_cli_removes_document(
    cli_delete: ModuleType,
    db: mongomock.Database,
) -> None:
    coll = db.get_collection(SAMPLES_COLLECTION)
    coll.insert_one(
        {"sample_id": "sample1", "case_id": "caseA", "genome_build": GenomeBuild(37)}
    )

    cli_delete.sample.callback(sample_id="sample1", genome_build=37, case_id="caseA")

    assert coll.find_one({"sample_id": "sample1"}) is None


def test_delete_case_cli_removes_case_samples_and_sample_annotations(
    cli_delete: ModuleType,
    db: mongomock.Database,
) -> None:
    samples = db.get_collection(SAMPLES_COLLECTION)
    samples.insert_many(
        [
            {
                "sample_id": "sample1",
                "case_id": "caseA",
                "genome_build": GenomeBuild(38),
            },
            {
                "sample_id": "sample2",
                "case_id": "caseA",
                "genome_build": GenomeBuild(38),
            },
            {
                "sample_id": "sample3",
                "case_id": "caseA",
                "genome_build": GenomeBuild(37),
            },
            {
                "sample_id": "sample4",
                "case_id": "caseB",
                "genome_build": GenomeBuild(38),
            },
        ]
    )

    sample_tracks = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    sample_annots = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)

    deleted_track = SampleAnnotationTrack(
        sample_id="sample1",
        case_id="caseA",
        name="track-del",
        description="",
        genome_build=GenomeBuild(38),
    )
    kept_track = SampleAnnotationTrack(
        sample_id="sample4",
        case_id="caseB",
        name="track-keep",
        description="",
        genome_build=GenomeBuild(38),
    )

    deleted_track_id = sample_tracks.insert_one(deleted_track.model_dump()).inserted_id
    kept_track_id = sample_tracks.insert_one(kept_track.model_dump()).inserted_id
    sample_annots.insert_many(
        [
            {
                "track_id": deleted_track_id,
                "sample_id": "sample1",
                "case_id": "caseA",
                "chrom": "1",
                "start": 1,
                "end": 10,
                "name": "rec",
                "color": [0, 0, 0],
            },
            {
                "track_id": kept_track_id,
                "sample_id": "sample4",
                "case_id": "caseB",
                "chrom": "1",
                "start": 1,
                "end": 10,
                "name": "rec",
                "color": [0, 0, 0],
            },
        ]
    )

    cli_delete.case.callback(case_id="caseA", genome_build=GenomeBuild(38), force=True)

    assert (
        samples.count_documents({"case_id": "caseA", "genome_build": GenomeBuild(38)})
        == 0
    )
    assert (
        samples.count_documents({"case_id": "caseA", "genome_build": GenomeBuild(37)})
        == 1
    )
    assert (
        samples.count_documents({"case_id": "caseB", "genome_build": GenomeBuild(38)})
        == 1
    )

    assert (
        sample_tracks.count_documents(
            {"case_id": "caseA", "genome_build": GenomeBuild(38)}
        )
        == 0
    )
    assert (
        sample_tracks.count_documents(
            {"case_id": "caseB", "genome_build": GenomeBuild(38)}
        )
        == 1
    )
    assert sample_annots.count_documents({"track_id": deleted_track_id}) == 0
    assert sample_annots.count_documents({"track_id": kept_track_id}) == 1


def test_delete_case_cli_raises_on_missing_case(
    cli_delete: ModuleType,
    db: mongomock.Database,
) -> None:
    db.get_collection(SAMPLES_COLLECTION).insert_one(
        {"sample_id": "sample1", "case_id": "caseA", "genome_build": GenomeBuild(38)}
    )

    with pytest.raises(
        click.ClickException,
        match="No samples found for case_id 'missing' and genome build '38'",
    ):
        cli_delete.case.callback(
            case_id="missing",
            genome_build=GenomeBuild(38),
            force=True,
        )


def test_load_case_cli_from_yaml(
    cli_load: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
) -> None:
    tracks_dir = tmp_path / "tracks"
    tracks_dir.mkdir()
    meta_dir = tmp_path / "meta"
    meta_dir.mkdir()
    annots_dir = tmp_path / "annotations"
    annots_dir.mkdir()

    child_baf = write_sample_track(tracks_dir / "child.baf.gz")
    child_cov = write_sample_track(tracks_dir / "child.cov.gz")
    write_sample_track(tracks_dir / "mother.baf.gz")
    write_sample_track(tracks_dir / "mother.cov.gz")
    write_sample_track(tracks_dir / "father.baf.gz")
    write_sample_track(tracks_dir / "father.cov.gz")

    shared_meta = meta_dir / "shared.tsv"
    shared_meta.write_text("type\tvalue\ncohort\ttrio\n")
    child_meta = meta_dir / "child.tsv"
    child_meta.write_text("type\tvalue\nrole\tproband\n")

    (annots_dir / "child_events.bed").write_text(
        "1\t10\t20\tchild event\t0\t+\t.\t.\trgb(0,0,255)\n"
    )
    (annots_dir / "child_review.tsv").write_text(
        "chromosome\tstart\tstop\tname\tcomments\n"
        "1\t10\t20\tchild event\tReview pending\n"
    )

    config_path = tmp_path / "case.yml"
    config_path.write_text(
        (
            "case_id: case_trio\n"
            "display_case_id: case_trio_display\n"
            "genome_build: 38\n"
            "samples:\n"
            "  - sample_id: child\n"
            "    baf: tracks/child.baf.gz\n"
            "    coverage: tracks/child.cov.gz\n"
            "    sample_type: proband\n"
            "    sex: M\n"
            "    meta_files:\n"
            "      - meta/shared.tsv\n"
            "      - meta/child.tsv\n"
            "    sample_annotations:\n"
            "      - file: annotations/child_events.bed\n"
            "        name: child-events\n"
            "      - file: annotations/child_review.tsv\n"
            "        name: child-review\n"
            "        format: tsv\n"
            "  - sample_id: mother\n"
            "    baf: tracks/mother.baf.gz\n"
            "    coverage: tracks/mother.cov.gz\n"
            "    sample_type: mother\n"
            "    sex: F\n"
            "    meta_files:\n"
            "      - meta/shared.tsv\n"
            "  - sample_id: father\n"
            "    baf: tracks/father.baf.gz\n"
            "    coverage: tracks/father.cov.gz\n"
            "    sample_type: father\n"
            "    sex: M\n"
            "    meta_files:\n"
            "      - meta/shared.tsv\n"
        )
    )

    cli_load.case.callback(config_file=config_path)

    coll = db.get_collection(SAMPLES_COLLECTION)
    assert coll.count_documents({"case_id": "case_trio"}) == 3

    child_doc = coll.find_one({"sample_id": "child", "case_id": "case_trio"})
    assert child_doc is not None
    assert child_doc["display_case_id"] == "case_trio_display"
    assert child_doc["sex"] == "M"
    assert child_doc["sample_type"] == "proband"
    assert Path(child_doc["baf_file"]) == child_baf
    assert Path(child_doc["coverage_file"]) == child_cov
    assert {meta["file_name"] for meta in child_doc["meta"]} == {
        shared_meta.name,
        child_meta.name,
    }

    mother_doc = coll.find_one({"sample_id": "mother", "case_id": "case_trio"})
    assert mother_doc is not None
    assert mother_doc["display_case_id"] == "case_trio_display"
    assert mother_doc["sex"] == "F"
    assert mother_doc["sample_type"] == "mother"
    assert len(mother_doc["meta"]) == 1
    assert mother_doc["meta"][0]["file_name"] == shared_meta.name

    father_doc = coll.find_one({"sample_id": "father", "case_id": "case_trio"})
    assert father_doc is not None
    assert father_doc["display_case_id"] == "case_trio_display"
    assert father_doc["sex"] == "M"
    assert father_doc["sample_type"] == "father"
    assert len(father_doc["meta"]) == 1
    assert father_doc["meta"][0]["file_name"] == shared_meta.name

    sample_tracks = db.get_collection(SAMPLE_ANNOTATION_TRACKS_COLLECTION)
    sample_annots = db.get_collection(SAMPLE_ANNOTATIONS_COLLECTION)
    assert sample_tracks.count_documents({}) == 2
    assert sample_annots.count_documents({}) == 2

    sample_track_doc = sample_tracks.find_one({"name": "child-events"})
    assert sample_track_doc is not None
    assert sample_track_doc["sample_id"] == "child"
    assert sample_track_doc["case_id"] == "case_trio"

    review_track = sample_tracks.find_one({"name": "child-review"})
    assert review_track is not None
    review_record = sample_annots.find_one({"track_id": review_track["_id"]})
    assert review_record is not None
    assert [comment["comment"] for comment in review_record["comments"]] == [
        "Review pending"
    ]


@pytest.mark.parametrize("options", [[], ["--update", "--force"]])
def test_case_load_rejects_repeated_yaml_sample_ids_before_loading(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path, options: list[str]
) -> None:
    write_sample_track(tmp_path / "track.gz")
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - {sample_id: first, baf: track.gz, coverage: track.gz}\n"
        "  - {sample_id: second, baf: track.gz, coverage: track.gz}\n"
        "  - {sample_id: first, baf: missing.gz, coverage: track.gz}\n"
        "  - {sample_id: second, baf: track.gz, coverage: track.gz}\n"
    )

    result = CliRunner().invoke(cli_load.case, [*options, str(manifest)])

    assert result.exit_code == 2
    assert "Case YAML repeats sample IDs 'first', 'second'" in result.output
    assert db[SAMPLES_COLLECTION].count_documents({}) == 0


@pytest.mark.parametrize("options", [[], ["--update", "--force"]])
def test_case_load_rejects_repeated_annotation_names_before_loading(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path, options: list[str]
) -> None:
    """Reject duplicate track names in the manifest before saving any samples."""
    write_sample_track(tmp_path / "track.gz")
    (tmp_path / "review.bed").write_text(
        "1\t10\t20\tregion\t0\t+\t.\t.\trgb(0,0,255)\n"
    )
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - {sample_id: first, baf: track.gz, coverage: track.gz}\n"
        "  - sample_id: second\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sample_annotations:\n"
        "      - {name: review, file: missing.bed}\n"
        "      - {name: review, file: review.bed}\n"
    )

    result = CliRunner().invoke(cli_load.case, [*options, str(manifest)])

    assert result.exit_code == 2
    assert (
        "Case YAML repeats annotation track names 'review' for sample 'second'"
        in result.output
    )
    assert db[SAMPLES_COLLECTION].count_documents({}) == 0
    assert db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].count_documents({}) == 0


@pytest.mark.parametrize("options", [[], ["--force"]])
def test_case_load_requires_update_for_existing_case(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path, options: list[str]
) -> None:
    write_sample_track(tmp_path / "track.gz")
    manifest = tmp_path / "case.yml"
    case_header = "case_id: demo\ngenome_build: 38\nsamples:\n"
    manifest.write_text(
        case_header + "  - {sample_id: original, baf: track.gz, coverage: track.gz}\n"
    )
    runner = CliRunner()
    result = runner.invoke(cli_load.case, [str(manifest)])
    assert result.exit_code == 0
    samples = db[SAMPLES_COLLECTION]
    original = samples.find_one()
    assert original is not None

    manifest.write_text(
        case_header + "  - {sample_id: new, baf: track.gz, coverage: track.gz}\n"
    )
    result = runner.invoke(cli_load.case, [*options, str(manifest)])

    assert result.exit_code == 1
    assert 'Case "demo" already exists' in result.output
    assert "Use --update to load into this case" in result.output
    assert list(samples.find()) == [original]

    result = runner.invoke(cli_load.case, ["--update", str(manifest)])

    assert result.exit_code == 0
    assert set(samples.distinct("sample_id")) == {"original", "new"}
    assert samples.find_one({"sample_id": "original"}) == original


def test_case_load_skips_existing_sample_and_continues(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    track = write_sample_track(tmp_path / "track.gz")
    meta = tmp_path / "meta.tsv"
    meta.write_text("type\tvalue\nA\t1\n")
    runner = CliRunner()
    identity = ["-n", "demo", "-i", "first", "-b", "38"]
    files = ["-a", str(track), "-c", str(track), "--meta", str(meta)]
    result = runner.invoke(cli_load.sample, [*identity, *files])
    assert result.exit_code == 0
    samples = db[SAMPLES_COLLECTION]
    original = samples.find_one({"sample_id": "first"})

    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: moved-baf.gz\n"
        "    coverage: moved-coverage.gz\n"
        "    meta_files: [moved-meta.tsv]\n"
        "    sample_annotations: [{name: skipped, file: missing.bed}]\n"
        "  - {sample_id: last, baf: track.gz, coverage: track.gz}\n"
    )

    result = runner.invoke(cli_load.case, ["--update", str(manifest)])

    assert result.exit_code == 0
    assert "Skipped existing sample(s): first" in result.output
    assert (
        "1 sample(s), 0 meta file reference(s), and 0 sample annotation track(s)"
        in result.output
    )
    assert set(samples.distinct("sample_id")) == {"first", "last"}
    assert samples.find_one({"sample_id": "first"}) == original
    loaded = list(samples.find())

    result = runner.invoke(cli_load.case, ["--update", str(manifest)])

    assert result.exit_code == 0
    assert "Skipped existing sample(s): first, last" in result.output
    assert (
        "0 sample(s), 0 meta file reference(s), and 0 sample annotation track(s)"
        in result.output
    )
    assert list(samples.find()) == loaded


def test_case_load_can_retry_after_fixing_an_annotation_file(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    """A failed annotation file leaves its sample available to load on retry."""
    write_sample_track(tmp_path / "track.gz")
    (tmp_path / "track.bed").write_text("1\t10\t20\tregion\t0\t+\t.\t.\trgb(0,0,255)\n")
    annotation = tmp_path / "review.tsv"
    header = "chromosome\tstart\tend\tname\n"
    annotation.write_text(header)
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - {sample_id: first, baf: track.gz, coverage: track.gz}\n"
        "  - sample_id: second\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sample_annotations:\n"
        "      - {name: regions, file: track.bed}\n"
        "      - {name: review, file: review.tsv, format: tsv}\n"
    )
    runner = CliRunner()
    result = runner.invoke(cli_load.case, [str(manifest)])

    assert result.exit_code == 1
    assert "The sample annotation file contains no intervals" in result.output
    assert db[SAMPLES_COLLECTION].distinct("sample_id") == ["first"]
    assert db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].count_documents({}) == 0

    annotation.write_text(header + "1\t30\t40\treview\n")
    result = runner.invoke(cli_load.case, ["--update", str(manifest)])

    assert result.exit_code == 0
    assert "Skipped existing sample(s): first" in result.output
    assert set(db[SAMPLES_COLLECTION].distinct("sample_id")) == {"first", "second"}
    assert set(db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].distinct("name")) == {
        "regions",
        "review",
    }
    assert (
        db[SAMPLE_ANNOTATIONS_COLLECTION].count_documents({"sample_id": "second"}) == 2
    )


def test_case_load_force_replaces_metadata_and_annotations(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    """Forced case loads replace the full metadata and annotation lists."""
    write_sample_track(tmp_path / "track.gz")
    replacement_track = write_sample_track(tmp_path / "replacement.gz")
    replaced_meta = tmp_path / "replaced.tsv"
    replaced_meta.write_text("type\tvalue\nA\t1\n")
    (tmp_path / "old.tsv").write_text("type\tvalue\nB\t2\n")
    (tmp_path / "old.bed").write_text("1\t10\t20\told\t0\t+\t.\t.\trgb(0,0,255)\n")
    replacement_annotation = tmp_path / "replacement.tsv"
    replacement_annotation.write_text(
        "chromosome\tstart\tend\tname\n1\t30\t40\treplacement\n"
    )
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sex: M\n"
        "    meta_files: [replaced.tsv, old.tsv]\n"
        "    sample_annotations: [{name: review, file: old.bed}, {name: omitted, file: old.bed}]\n"
        "  - sample_id: second\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    meta_files: [old.tsv]\n"
        "    sample_annotations: [{name: old, file: old.bed}]\n"
    )
    runner = CliRunner()
    result = runner.invoke(cli_load.case, [str(manifest)])
    assert result.exit_code == 0
    samples = db[SAMPLES_COLLECTION]
    samples.update_one(
        {"sample_id": "first"},
        {"$set": {"created_at": datetime(2020, 1, 1, tzinfo=timezone.utc)}},
    )
    original_first = samples.find_one({"sample_id": "first"})
    original_second = samples.find_one({"sample_id": "second"})
    assert original_first is not None
    assert original_second is not None and original_second["meta"]

    replaced_meta.write_text("type\tvalue\nA\t3\n")
    (tmp_path / "new.tsv").write_text("type\tvalue\nC\t4\n")
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: replacement.gz\n"
        "    coverage: replacement.gz\n"
        "    sex: F\n"
        "    meta_files: [replaced.tsv, new.tsv]\n"
        "    sample_annotations: [{name: review, file: replacement.tsv, format: tsv}]\n"
        "  - {sample_id: second, baf: replacement.gz, coverage: replacement.gz}\n"
        "  - {sample_id: third, baf: replacement.gz, coverage: replacement.gz}\n"
    )

    result = runner.invoke(cli_load.case, ["--update", "--force", str(manifest)])

    assert result.exit_code == 0, result.output
    assert (
        "3 sample(s), 2 meta file reference(s), and 1 sample annotation track(s)"
        in result.output
    )
    assert set(samples.distinct("sample_id")) == {"first", "second", "third"}
    first = samples.find_one({"sample_id": "first"})
    second = samples.find_one({"sample_id": "second"})
    third = samples.find_one({"sample_id": "third"})
    assert first is not None and second is not None and third is not None
    assert first["_id"] == original_first["_id"]
    assert first["created_at"] > original_first["created_at"]
    assert first["sex"] == "F"
    assert first["baf_file"] == str(replacement_track)
    assert first["coverage_file"] == str(replacement_track)
    assert [
        (entry["file_name"], entry["data"][0]["value"]) for entry in first["meta"]
    ] == [
        ("replaced.tsv", "3"),
        ("new.tsv", "4"),
    ]
    assert second["baf_file"] == str(replacement_track)
    assert second["meta"] == []
    assert third["meta"] == []
    tracks = list(db[SAMPLE_ANNOTATION_TRACKS_COLLECTION].find())
    assert [(track["sample_id"], track["name"]) for track in tracks] == [
        ("first", "review")
    ]
    annotations = list(db[SAMPLE_ANNOTATIONS_COLLECTION].find())
    assert len(annotations) == 1
    assert annotations[0]["track_id"] == tracks[0]["_id"]
    assert annotations[0]["name"] == "replacement"
    assert annotations[0]["start"] == 31


def test_case_load_force_preserves_unrelated_tracks_for_new_sample(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    """Keep legacy preloaded tracks when a forced load inserts a new sample."""
    write_sample_track(tmp_path / "track.gz")
    (tmp_path / "review.bed").write_text(
        "1\t10\t20\tregion\t0\t+\t.\t.\trgb(0,0,255)\n"
    )
    tracks = db[SAMPLE_ANNOTATION_TRACKS_COLLECTION]
    legacy = SampleAnnotationTrack(
        sample_id="first", case_id="demo", name="legacy", genome_build=GenomeBuild(38)
    )
    legacy_id = tracks.insert_one(legacy.model_dump()).inserted_id
    annotations = db[SAMPLE_ANNOTATIONS_COLLECTION]
    annotations.insert_one({"track_id": legacy_id, "sample_id": "first"})
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sample_annotations: [{name: review, file: review.bed}]\n"
    )

    result = CliRunner().invoke(cli_load.case, ["--update", "--force", str(manifest)])

    assert result.exit_code == 0
    assert set(tracks.distinct("name")) == {"legacy", "review"}
    assert annotations.count_documents({"track_id": legacy_id}) == 1


def test_case_load_force_validates_annotations_before_overwriting_sample(
    cli_load: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    """A bad replacement file leaves the existing sample and tracks intact."""
    write_sample_track(tmp_path / "track.gz")
    (tmp_path / "track.bed").write_text("1\t10\t20\told\t0\t+\t.\t.\trgb(0,0,255)\n")
    (tmp_path / "empty.tsv").write_text("chromosome\tstart\tend\tname\n")
    manifest = tmp_path / "case.yml"
    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sex: M\n"
        "    sample_annotations: [{name: review, file: track.bed}]\n"
    )
    runner = CliRunner()
    result = runner.invoke(cli_load.case, [str(manifest)])
    assert result.exit_code == 0
    collections = [
        db[SAMPLES_COLLECTION],
        db[SAMPLE_ANNOTATION_TRACKS_COLLECTION],
        db[SAMPLE_ANNOTATIONS_COLLECTION],
    ]
    original = [list(collection.find()) for collection in collections]

    manifest.write_text(
        "case_id: demo\ngenome_build: 38\nsamples:\n"
        "  - sample_id: first\n"
        "    baf: track.gz\n"
        "    coverage: track.gz\n"
        "    sex: F\n"
        "    sample_annotations:\n"
        "      - {name: review, file: track.bed}\n"
        "      - {name: invalid, file: empty.tsv, format: tsv}\n"
    )
    result = runner.invoke(cli_load.case, ["--update", "--force", str(manifest)])

    assert result.exit_code == 1
    assert "The sample annotation file contains no intervals" in result.output
    assert [list(collection.find()) for collection in collections] == original


def test_load_case_cli_from_yaml_without_display_case_id(
    cli_load: ModuleType,
    db: mongomock.Database,
    tmp_path: Path,
) -> None:
    tracks_dir = tmp_path / "tracks_no_display"
    tracks_dir.mkdir()
    write_sample_track(tracks_dir / "child.baf.gz")
    write_sample_track(tracks_dir / "child.cov.gz")

    config_path = tmp_path / "case_no_display.yml"
    config_path.write_text(
        (
            "case_id: case_no_display\n"
            "genome_build: 38\n"
            "samples:\n"
            "  - sample_id: child\n"
            "    baf: tracks_no_display/child.baf.gz\n"
            "    coverage: tracks_no_display/child.cov.gz\n"
        )
    )

    cli_load.case.callback(config_file=config_path)

    child_doc = db.get_collection(SAMPLES_COLLECTION).find_one(
        {"sample_id": "child", "case_id": "case_no_display"}
    )
    assert child_doc is not None
    assert child_doc.get("display_case_id") is None


def test_load_case_cli_rejects_top_level_meta_files(
    cli_load: ModuleType,
    tmp_path: Path,
) -> None:
    tracks_dir = tmp_path / "tracks"
    tracks_dir.mkdir()
    meta_dir = tmp_path / "meta"
    meta_dir.mkdir()
    write_sample_track(tracks_dir / "child.baf.gz")
    write_sample_track(tracks_dir / "child.cov.gz")
    (meta_dir / "shared.tsv").write_text("type\tvalue\ncohort\ttrio\n")

    config_path = tmp_path / "case.yml"
    config_path.write_text(
        (
            "case_id: case_trio\n"
            "genome_build: 38\n"
            "meta_files:\n"
            "  - meta/shared.tsv\n"
            "samples:\n"
            "  - sample_id: child\n"
            "    baf: tracks/child.baf.gz\n"
            "    coverage: tracks/child.cov.gz\n"
        )
    )

    with pytest.raises(click.UsageError, match="meta_files"):
        cli_load.case.callback(config_file=config_path)


def test_load_case_cli_rejects_top_level_annotations(
    cli_load: ModuleType,
    tmp_path: Path,
) -> None:
    tracks_dir = tmp_path / "tracks"
    tracks_dir.mkdir()
    annots_dir = tmp_path / "annotations"
    annots_dir.mkdir()
    write_sample_track(tracks_dir / "child.baf.gz")
    write_sample_track(tracks_dir / "child.cov.gz")
    (annots_dir / "cnv.bed").write_text("1\t0\t10\tgain\t0\t+\t.\t.\trgb(255,0,0)\n")

    config_path = tmp_path / "case.yml"
    config_path.write_text(
        (
            "case_id: case_trio\n"
            "genome_build: 38\n"
            "samples:\n"
            "  - sample_id: child\n"
            "    baf: tracks/child.baf.gz\n"
            "    coverage: tracks/child.cov.gz\n"
            "annotations:\n"
            "  - file: annotations/cnv.bed\n"
        )
    )

    with pytest.raises(click.UsageError, match="annotations"):
        cli_load.case.callback(config_file=config_path)


def test_update_sample_requires_force_to_replace_metadata(
    cli_load: ModuleType, cli_update: ModuleType, db: mongomock.Database, tmp_path: Path
) -> None:
    track = write_sample_track(tmp_path / "track.gz")
    meta = tmp_path / "meta.tsv"
    meta.write_text("type\tvalue\nA\t1\n")
    runner = CliRunner()
    identity = ["-n", "demo", "-i", "first", "-b", "38"]
    files = ["-a", str(track), "-c", str(track), "--meta", str(meta)]
    result = runner.invoke(cli_load.sample, [*identity, *files, "--sex", "M"])
    assert result.exit_code == 0
    original = db[SAMPLES_COLLECTION].find_one()
    meta.write_text("type\tvalue\nA\t2\n")

    args = [*identity, "--meta", str(meta), "--sex", "F"]
    result = runner.invoke(cli_update.sample, args)

    assert result.exit_code == 1
    assert 'Metadata file "meta.tsv" already exists' in result.output
    assert "Use --force to replace it." in result.output
    assert db[SAMPLES_COLLECTION].find_one() == original

    result = runner.invoke(cli_update.sample, [*args, "--force"])

    assert result.exit_code == 0
    updated = db[SAMPLES_COLLECTION].find_one()
    assert updated is not None
    assert updated["sex"] == "F"
    assert updated["meta"][0]["data"][0]["value"] == "2"


def test_update_sample_updates_document(
    cli_update: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    db: mongomock.Database,
) -> None:
    existing_sample_file = write_sample_track(tmp_path / "existing_sample")
    existing_meta = MetaEntry(
        id="existing-id",
        file_name="meta.tsv",
        row_name_header=None,
        data=[MetaValue(type="old", value="x")],
    )
    other_meta = MetaEntry(
        id="other-id",
        file_name="other.tsv",
        row_name_header=None,
        data=[MetaValue(type="B", value="2")],
    )
    sample_obj = SampleInfo(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        baf_file=existing_sample_file,
        coverage_file=existing_sample_file,
        sample_type=None,
        sex=None,
        meta=[existing_meta, other_meta],
    )

    monkeypatch.setattr(
        cli_update,
        "get_sample",
        lambda db, sample_id, case_id, genome_build: sample_obj,
    )
    # monkeypatch.setattr(update_sample_cmd, "parse_meta_file", lambda p: "META")

    meta_file = tmp_path / "meta.tsv"
    meta_file.write_text("type\tvalue\nA\t1\n")

    baf_file = write_sample_track(tmp_path / "baf.gz")
    cov_file = write_sample_track(tmp_path / "cov.gz")

    # assert update_sample_cmd.sample.callback is not None

    cli_update.sample.callback(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(37),
        sample_type="tumor",
        sex=SampleSex("M"),
        baf=baf_file,
        coverage=cov_file,
        meta_file=meta_file,
        force=True,
    )

    coll = db.get_collection(SAMPLES_COLLECTION)
    doc = coll.find_one(
        {"sample_id": "sample1", "case_id": "caseA", "genome_build": GenomeBuild(37)}
    )
    assert doc is not None
    assert doc["sample_type"] == "tumor"
    assert doc.get("sex") in ("M", SampleSex("M"), SampleSex.MALE)
    assert Path(doc["baf_file"]) == baf_file
    assert Path(doc["coverage_file"]) == cov_file

    LOG.debug(doc)

    meta = doc.get("meta")
    assert meta is not None
    assert len(meta) == 2

    meta_by_file_name = {entry["file_name"]: entry for entry in meta}
    assert set(meta_by_file_name) == {"meta.tsv", "other.tsv"}

    updated_meta = meta_by_file_name["meta.tsv"]
    assert len(updated_meta["data"]) == 1
    assert updated_meta["data"][0]["type"] == "A"
    assert updated_meta["data"][0]["value"] == "1"
    assert updated_meta["data"][0]["row_name"] is None
    assert updated_meta["data"][0]["color"] == "rgb(0,0,0)"

    preserved_meta = meta_by_file_name["other.tsv"]
    assert len(preserved_meta["data"]) == 1
    assert preserved_meta["data"][0]["type"] == "B"
    assert preserved_meta["data"][0]["value"] == "2"


def _build_sample(sample_file: Path) -> SampleInfo:
    return SampleInfo(
        sample_id="sample1",
        case_id="caseA",
        genome_build=GenomeBuild(38),
        baf_file=sample_file,
        coverage_file=sample_file,
    )


def test_update_sample_modifies_collection(db: Any, tmp_path: Path) -> None:

    sample_file = write_sample_track(tmp_path / "sample.bed")
    sample_obj = _build_sample(sample_file)
    update_sample(db, sample_obj)

    coll = db.get_collection(SAMPLES_COLLECTION)
    doc = coll.find_one(
        {"sample_id": "sample1", "case_id": "caseA", "genome_build": GenomeBuild(38)}
    )

    assert doc is not None

    sample_obj.sample_type = "tumor"
