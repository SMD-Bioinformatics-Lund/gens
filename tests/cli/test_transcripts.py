import gzip
from pathlib import Path
from typing import Any

import mongomock
import pytest
from click.testing import CliRunner

from gens.constants import ENSEMBL_CANONICAL, MANE_PLUS_CLINICAL, MANE_SELECT
from gens.db.collections import TRANSCRIPTS_COLLECTION
from gens.models.genomic import GenomeBuild


def _build_transcript():
    from gens.models.annotation import TranscriptRecord

    return TranscriptRecord.model_validate(
        {
            "transcript_id": "t1",
            "transcript_biotype": "protein_coding",
            "gene_name": "GENE1",
            "mane": None,
            "hgnc_id": "1",
            "refseq_id": "rs1",
            "features": [],
            "chrom": "1",
            "start": 1,
            "end": 10,
            "strand": "+",
            "genome_build": 38,
        }
    )


def test_load_transcripts_invokes_crud(
    cli_load: Any,
    tmp_path: Path,
    db: mongomock.Database,
):

    gtf = tmp_path / "transcript.gtf"
    gtf_content = (
        "\t".join(
            [
                "1",
                "ensembl",
                "transcript",
                "1",
                "10",
                ".",
                "+",
                ".",
                'gene_id "G1"; gene_name "GENE1"; transcript_id "t1"; transcript_biotype "protein_coding";',
            ]
        )
        + "\t"
    )
    gtf.write_text(gtf_content)
    mane = tmp_path / "mane.txt"
    mane.write_text(
        "Ensembl_nuc\tHGNC_ID\tRefSeq_nuc\tMANE_status\n"
        "t1\tHGNC:1\trs1\tMANE Select\n"
    )

    assert cli_load.transcripts.callback is not None

    cli_load.transcripts.callback(
        file=str(gtf), mane=str(mane), genome_build=GenomeBuild(38)
    )

    coll = db.get_collection(TRANSCRIPTS_COLLECTION)

    assert coll.count_documents({}) == 1
    rec = coll.find_one({})
    assert rec is not None
    assert rec["transcript_id"] == "t1"
    assert rec["gene_name"] == "GENE1"
    assert rec["hgnc_id"] == "1"
    assert rec["refseq_id"] == "rs1"
    assert rec["mane"] == "MANE Select"


def test_create_transcripts_adds_documents(
    monkeypatch: pytest.MonkeyPatch, db: mongomock.Database
) -> None:

    from gens.crud import transcripts as transcripts_mod

    monkeypatch.setattr(transcripts_mod, "register_data_update", lambda db, col: None)

    coll = db.get_collection(TRANSCRIPTS_COLLECTION)

    tr = _build_transcript()
    transcripts_mod.create_transcripts([tr], db)

    assert coll.count_documents({}) == 1
    assert coll.find_one({"transcript_id": "t1"}) is not None


def _gtf_transcript(transcript_id, version="1", canonical_tag=False):
    line = (
        "21\tensembl\ttranscript\t36160098\t36421641\t.\t-\t.\t"
        'gene_id "ENSG00000159216"; gene_name "RUNX1"; '
        f'transcript_id "{transcript_id}"; transcript_version "{version}"; '
        'transcript_biotype "protein_coding";'
    )
    return line + (' tag "Ensembl_canonical";\n' if canonical_tag else "\n")


def test_grch37_replaces_only_its_build_with_ensembl_selection(cli_load, tmp_path, db):
    canonical = "ENST00000300305"
    gene = tmp_path / "gene.txt.gz"
    with gzip.open(gene, "wt", encoding="latin-1") as fh:
        fh.write(
            "\t".join(["727355", *([""] * 11), "2323441", "ENSG00000159216"]) + "\n"
        )
    transcript = tmp_path / "transcript.txt"
    transcript.write_text(
        "\t".join(["2323441", "727355", *([""] * 12), canonical, "3"]) + "\n"
    )
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh37.p13\n"
        + _gtf_transcript(canonical, "3")
        + _gtf_transcript("alternative", canonical_tag=True)
    )
    args = [
        "transcripts-grch37",
        "--file",
        str(gtf),
        "--gene-table",
        str(gene),
        "--transcript-table",
        str(transcript),
        "--replace",
    ]
    coll = db[TRANSCRIPTS_COLLECTION]
    original38 = _build_transcript().model_dump()
    coll.insert_one(original38)
    coll.insert_one({"genome_build": 37, "transcript_id": "old"})

    runner = CliRunner()
    result = runner.invoke(cli_load.load, args)
    assert result.exit_code == 0, result.output
    assert {r["transcript_id"]: r["mane"] for r in coll.find({"genome_build": 37})} == {
        canonical: ENSEMBL_CANONICAL,
        "alternative": None,
    }
    assert coll.find_one({"genome_build": 38}) == original38
    assert db.updates.count_documents({"track": "transcripts"}) == 1

    gtf.write_text(_gtf_transcript(canonical, "2", canonical_tag=True))
    assert runner.invoke(cli_load.load, args).exit_code == 0
    assert [
        (r["transcript_id"], r["mane"]) for r in coll.find({"genome_build": 37})
    ] == [(canonical, None)]
    assert coll.find_one({"genome_build": 38}) == original38

    gtf.write_text("#!genome-build GRCh38.p14\n" + _gtf_transcript("wrong-build"))
    result = runner.invoke(cli_load.load, args)
    assert result.exit_code != 0
    assert "Expected GRCh37 GTF" in result.output
    assert coll.count_documents({}) == 2
    assert coll.find_one({"transcript_id": canonical}) is not None


def test_grch38_prioritizes_mane_and_uses_gtf_tags(cli_load, tmp_path, db):
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh38.p14\n"
        + _gtf_transcript("select", canonical_tag=True)
        + _gtf_transcript("clinical")
        + _gtf_transcript("ensembl", canonical_tag=True)
        + _gtf_transcript("alternative")
    )
    mane = tmp_path / "mane.txt"
    mane.write_text(
        "Ensembl_nuc\tHGNC_ID\tRefSeq_nuc\tMANE_status\n"
        "select.1\tHGNC:10471\tNM_1\tMANE Select\n"
        "clinical.1\tHGNC:10471\tNM_2\tMANE Plus Clinical\n"
    )
    result = CliRunner().invoke(
        cli_load.load, ["transcripts-grch38", "--file", str(gtf), "--mane", str(mane)]
    )
    assert result.exit_code == 0, result.output
    assert {
        r["transcript_id"]: r["mane"] for r in db.transcripts.find({"genome_build": 38})
    } == {
        "select": MANE_SELECT,
        "clinical": MANE_PLUS_CLINICAL,
        "ensembl": ENSEMBL_CANONICAL,
        "alternative": None,
    }


def test_failed_replacement_preserves_records_and_cache(db, monkeypatch):
    from gens.crud.transcripts import create_transcripts

    tr = _build_transcript()
    create_transcripts([tr], db)
    original = db.transcripts.find_one()
    update = db.updates.find_one()

    def fail_insert(*args, **kwargs):
        raise RuntimeError("interrupted import")

    monkeypatch.setattr(db.transcripts_loading, "insert_many", fail_insert)
    with pytest.raises(RuntimeError, match="interrupted import"):
        create_transcripts([tr], db, replace_build=GenomeBuild.HG38)
    assert list(db.transcripts.find()) == [original]
    assert db.updates.find_one() == update
    assert "transcripts_loading" not in db.list_collection_names()


def test_concurrent_import_preserves_active_staging_collection(db):
    from gens.crud.transcripts import create_transcripts

    active_import = {"_id": "transcript-import"}
    db.transcripts_loading.insert_one(active_import)
    with pytest.raises(ValueError, match="A transcript import already owns"):
        create_transcripts([_build_transcript()], db, replace_build=GenomeBuild.HG38)
    assert db.transcripts_loading.find_one() == active_import
    assert db.transcripts.count_documents({}) == 0
