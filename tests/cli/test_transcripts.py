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


def test_load_transcripts_confirms_replacement(
    cli_load: Any,
    tmp_path: Path,
    db: mongomock.Database,
):
    """Load a new build directly and require approval to reload it."""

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

    args = ["transcripts", "-b", "38", "--file", str(gtf), "--mane", str(mane)]
    runner = CliRunner()
    result = runner.invoke(cli_load.load, args)
    assert result.exit_code == 0, result.output

    coll = db.get_collection(TRANSCRIPTS_COLLECTION)

    assert coll.count_documents({}) == 1
    rec = coll.find_one({})
    assert rec is not None
    assert rec["transcript_id"] == "t1"
    assert rec["gene_name"] == "GENE1"
    assert rec["hgnc_id"] == "1"
    assert rec["refseq_id"] == "rs1"
    assert rec["mane"] == "MANE Select"

    declined = runner.invoke(cli_load.load, args, input="n\n")
    assert declined.exit_code == 1, declined.output
    assert "Replace the existing GRCh38 transcripts?" in declined.output
    assert list(coll.find()) == [rec]

    accepted = runner.invoke(cli_load.load, args, input="y\n")
    assert accepted.exit_code == 0, accepted.output
    assert coll.count_documents({}) == 1
    assert coll.find_one({"_id": rec["_id"]}) is None


def test_create_transcripts_replaces_directly(
    monkeypatch: pytest.MonkeyPatch, db: mongomock.Database
) -> None:

    from gens.crud import transcripts as transcripts_mod

    monkeypatch.setattr(transcripts_mod, "register_data_update", lambda db, col: None)

    def reject_staged_insert(*args, **kwargs):
        pytest.fail("A reload should write directly to the transcript collection")

    monkeypatch.setattr(db.transcripts_loading, "insert_many", reject_staged_insert)

    coll = db.get_collection(TRANSCRIPTS_COLLECTION)
    coll.insert_one({"genome_build": 38, "transcript_id": "old"})

    tr = _build_transcript()
    transcripts_mod.create_transcripts([tr], db, GenomeBuild.HG38)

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


def _core_tables(tmp_path, build, canonical_transcripts):
    gene = tmp_path / "gene.txt.gz"
    transcript = tmp_path / "transcript.txt"
    with gzip.open(gene, "wt", encoding="utf-8") as genes, transcript.open(
        "w", encoding="utf-8"
    ) as transcripts:
        for i, (gene_id, transcript_id, version) in enumerate(
            canonical_transcripts, start=1
        ):
            gene_pk, transcript_pk = str(i), str(i + 100)
            # Release 87 has one additional column before the canonical ID.
            prefix = [""] * (11 if build == 37 else 10)
            genes.write(
                "\t".join([gene_pk, *prefix, transcript_pk, gene_id, "1", "", ""])
                + "\n"
            )
            transcripts.write(
                "\t".join(
                    [
                        transcript_pk,
                        gene_pk,
                        *prefix,
                        "",
                        transcript_id,
                        version,
                        "",
                        "",
                    ]
                )
                + "\n"
            )
    return ["--gene-table", str(gene), "--transcript-table", str(transcript)]


def test_grch37_replaces_only_its_build_with_ensembl_selection(cli_load, tmp_path, db):
    canonical = "ENST00000300305"
    tables = _core_tables(tmp_path, 37, [("ENSG00000159216", canonical, "3")])
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh37.p13\n"
        + _gtf_transcript(canonical, "3")
        + _gtf_transcript("alternative", canonical_tag=True)
    )
    args = [
        "transcripts",
        "-b",
        "37",
        "--file",
        str(gtf),
        *tables,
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


@pytest.mark.parametrize("with_tables", [False, True])
def test_grch38_prioritizes_mane_and_uses_gtf_tags(cli_load, tmp_path, db, with_tables):
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh38.p14\n"
        + _gtf_transcript("select", canonical_tag=True)
        + _gtf_transcript("clinical")
        + _gtf_transcript("ensembl", canonical_tag=True)
        + _gtf_transcript("table-only").replace("ENSG00000159216", "G2")
        + _gtf_transcript("alternative")
    )
    mane = tmp_path / "mane.txt"
    mane.write_text(
        "Ensembl_nuc\tHGNC_ID\tRefSeq_nuc\tMANE_status\n"
        "select.1\tHGNC:10471\tNM_1\tMANE Select\n"
        "clinical.1\tHGNC:10471\tNM_2\tMANE Plus Clinical\n"
    )
    args = ["transcripts", "--genome-build", "38", "--file", str(gtf), "-m", str(mane)]
    if with_tables:
        args += _core_tables(
            tmp_path,
            38,
            [("ENSG00000159216", "select", "1"), ("G2", "table-only", "1")],
        )
    result = CliRunner().invoke(cli_load.load, args)
    assert result.exit_code == 0, result.output
    assert {
        r["transcript_id"]: r["mane"] for r in db.transcripts.find({"genome_build": 38})
    } == {
        "select": MANE_SELECT,
        "clinical": MANE_PLUS_CLINICAL,
        "ensembl": ENSEMBL_CANONICAL,
        "table-only": ENSEMBL_CANONICAL if with_tables else None,
        "alternative": None,
    }


@pytest.mark.parametrize(
    ("build", "options", "error"),
    [
        ("37", [], "GRCh37 requires --gene-table and --transcript-table"),
        ("37", ["--gene-table"], "GRCh37 requires --gene-table and --transcript-table"),
        (
            "37",
            ["--transcript-table"],
            "GRCh37 requires --gene-table and --transcript-table",
        ),
        (
            "37",
            ["--gene-table", "--transcript-table", "--mane"],
            "--mane is only supported for GRCh38",
        ),
        ("38", [], "GRCh38 requires --mane"),
        ("38", ["--gene-table", "--transcript-table"], "GRCh38 requires --mane"),
        (
            "38",
            ["--mane", "--gene-table"],
            "Supply --gene-table and --transcript-table together",
        ),
        (
            "38",
            ["--mane", "--transcript-table"],
            "Supply --gene-table and --transcript-table together",
        ),
    ],
)
def test_transcripts_requires_build_specific_inputs(
    cli_load, tmp_path, db, build, options, error
):
    reference = tmp_path / "reference"
    reference.touch()
    args = ["transcripts", "-b", build, "-f", str(reference)]
    for option in options:
        args.extend([option, str(reference)])
    result = CliRunner().invoke(cli_load.load, args)
    assert result.exit_code == 2
    assert error in result.output
    assert db.list_collection_names() == []


def test_grch38_rejects_an_invalid_mane_header(cli_load, tmp_path, db):
    gtf = tmp_path / "input.gtf"
    gtf.write_text(_gtf_transcript("alternative"))
    mane = tmp_path / "mane.txt"
    mane.write_text("not a MANE summary\n")
    result = CliRunner().invoke(
        cli_load.load, ["transcripts", "-b", "38", "-f", str(gtf), "-m", str(mane)]
    )
    assert result.exit_code == 1
    assert "Invalid MANE summary header" in result.output
    assert db.list_collection_names() == []


def test_failed_insert_removes_new_records(db, monkeypatch):
    from gens.crud.transcripts import create_transcripts

    tr = _build_transcript()
    create_transcripts([tr], db, GenomeBuild.HG38)
    update = db.updates.find_one()

    insert_many = db.transcripts.insert_many

    def fail_insert(documents):
        assert db.transcripts.count_documents({}) == 0
        insert_many(documents[:1])
        raise RuntimeError("interrupted import")

    monkeypatch.setattr(db.transcripts, "insert_many", fail_insert)
    with pytest.raises(RuntimeError, match="interrupted import"):
        create_transcripts([tr, tr], db, GenomeBuild.HG38)
    assert db.transcripts.count_documents({}) == 0
    assert db.updates.find_one() == update
    assert "transcripts_loading" not in db.list_collection_names()


def test_concurrent_import_preserves_active_lock(db):
    from gens.crud.transcripts import create_transcripts

    active_import = {"_id": "transcript-import"}
    db.transcripts_loading.insert_one(active_import)
    with pytest.raises(ValueError, match="A transcript import already owns"):
        create_transcripts([_build_transcript()], db, GenomeBuild.HG38)
    assert db.transcripts_loading.find_one() == active_import
    assert db.transcripts.count_documents({}) == 0
