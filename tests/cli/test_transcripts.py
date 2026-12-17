import gzip
import logging
from io import BytesIO, StringIO
from pathlib import Path
from typing import Any

import mongomock
import pytest
from click.testing import CliRunner
from pymongo.errors import OperationFailure

from gens.constants import ENSEMBL_CANONICAL, MANE_PLUS_CLINICAL, MANE_SELECT
from gens.crud.transcripts import create_transcripts
from gens.db.collections import TRANSCRIPTS_COLLECTION, TRANSCRIPTS_LOADING_COLLECTION
from gens.load.transcripts import CanonicalTranscript, build_transcripts
from gens.models.genomic import GenomeBuild


def _build_transcript():
    """Build a minimal GRCh38 transcript for database tests."""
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


class _TerminalInput(BytesIO):
    def isatty(self) -> bool:
        """Let Click read a scripted answer as interactive input."""
        return True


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
                'gene_id "G1"; gene_name "GENE1"; transcript_id "t1"; '
                'transcript_version "1"; transcript_biotype "protein_coding";',
            ]
        )
        + "\t"
    )
    gtf.write_text(gtf_content)
    mane = tmp_path / "mane.txt"
    mane.write_text(
        "Ensembl_nuc\tHGNC_ID\tRefSeq_nuc\tMANE_status\n"
        "t1.1\tHGNC:1\trs1\tMANE Select\n"
    )

    args = ["transcripts", "-b", "38", "--file", str(gtf), "--mane", str(mane)]
    coll = db.get_collection(TRANSCRIPTS_COLLECTION)
    other = {"genome_build": GenomeBuild.HG37, "transcript_id": "other"}
    coll.insert_one(other)
    runner = CliRunner()
    result = runner.invoke(cli_load.load, args)
    assert result.exit_code == 0, result.output

    assert coll.count_documents({}) == 2
    rec = coll.find_one({"genome_build": GenomeBuild.HG38})
    assert rec is not None
    assert rec["transcript_id"] == "t1"
    assert rec["gene_name"] == "GENE1"
    assert rec["hgnc_id"] == "1"
    assert rec["refseq_id"] == "rs1"
    assert rec["mane"] == MANE_SELECT

    db.updates.update_one(
        {"track": TRANSCRIPTS_COLLECTION}, {"$set": {"timestamp": None}}
    )
    gtf.write_text(_gtf_transcript("new"))
    accepted = runner.invoke(cli_load.load, args, input=_TerminalInput(b"y\n"))
    assert accepted.exit_code == 0, accepted.output
    assert "Replace the existing GRCh38 transcripts? [y/N]" in accepted.output
    assert coll.find_one({"genome_build": GenomeBuild.HG37}) == other
    records = coll.find({"genome_build": GenomeBuild.HG38})
    assert [record["transcript_id"] for record in records] == ["new"]
    assert (
        db.updates.find_one({"track": TRANSCRIPTS_COLLECTION})["timestamp"] is not None
    )


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        pytest.param(_TerminalInput(b"\n"), "Aborted", id="default"),
        pytest.param(_TerminalInput(b"n\n"), "Aborted", id="declined"),
        pytest.param(b"", "--replace", id="unattended"),
        pytest.param(b"y\n", "--replace", id="piped-yes"),
    ],
)
def test_transcript_reload_stops_before_parsing(
    cli_load, tmp_path, db, monkeypatch, answer, expected
):
    """Declining or piping an answer must leave the reference files untouched."""
    create_transcripts([_build_transcript()], db, GenomeBuild.HG38)
    original = db.transcripts.find_one()
    update = db.updates.find_one()
    reference = tmp_path / "reference"
    reference.touch()
    args = ["transcripts", "-b", "38", "-f", str(reference), "-m", str(reference)]

    def fail_open(*args, **kwargs):
        """Fail if the loader tries to open any input before confirmation."""
        pytest.fail("Reference file opened before confirmation")

    monkeypatch.setattr(cli_load, "open_text_or_gzip", fail_open)
    result = CliRunner().invoke(cli_load.load, args, input=answer)
    assert result.exit_code == 1, result.output
    assert "GRCh38" in result.output
    assert expected in result.output
    assert "Finished loading" not in result.output
    assert list(db.transcripts.find()) == [original]
    assert db.updates.find_one() == update
    assert TRANSCRIPTS_LOADING_COLLECTION not in db.list_collection_names()


def test_create_transcripts_publishes_all_batches(db: mongomock.Database) -> None:
    """Replace one build across multiple batches and keep the other build's IDs."""
    live = db.get_collection(TRANSCRIPTS_COLLECTION)
    original = {"genome_build": 38, "transcript_id": "old"}
    retained = {"genome_build": 37, "transcript_id": "other"}
    live.insert_many([original, retained])
    tr = _build_transcript()
    incoming = (tr.model_copy(update={"transcript_id": str(i)}) for i in range(1001))

    loaded_count = create_transcripts(incoming, db, GenomeBuild.HG38)

    assert loaded_count == 1001
    assert live.count_documents({}) == 1002
    assert live.find_one({"genome_build": 37}) == retained
    assert {doc["transcript_id"] for doc in live.find({"genome_build": 38})} == {
        str(i) for i in range(1001)
    }
    assert db.updates.count_documents({"track": "transcripts"}) == 1
    assert TRANSCRIPTS_LOADING_COLLECTION not in db.list_collection_names()


def _gtf_transcript(transcript_id, version="1", canonical_tag=False, *, chrom="21"):
    """Return one synthetic GTF transcript row with an optional Ensembl canonical tag."""
    line = (
        f"{chrom}\tensembl\ttranscript\t36160098\t36421641\t.\t-\t.\t"
        'gene_id "ENSG00000159216"; gene_name "RUNX1"; '
        f'transcript_id "{transcript_id}"; transcript_version "{version}"; '
        'transcript_biotype "protein_coding";'
    )
    return line + (' tag "Ensembl_canonical";\n' if canonical_tag else "\n")


def _core_tables(tmp_path, canonical_transcripts):
    """Write synthetic Ensembl core tables and return their CLI arguments.

    Each (gene ID, transcript ID, version) tuple supplies a canonical transcript
    for the linked rows in gene.txt.gz and transcript.txt under tmp_path.
    """
    gene = tmp_path / "gene.txt.gz"
    transcript = tmp_path / "transcript.txt"
    prefix = [""] * 10
    with gzip.open(gene, "wt", encoding="utf-8") as genes, transcript.open(
        "w", encoding="utf-8"
    ) as transcripts:
        for i, (gene_id, transcript_id, version) in enumerate(
            canonical_transcripts, start=1
        ):
            gene_pk, transcript_pk = str(i), str(i + 100)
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
    """Match GRCh37 canonical IDs and versions while preserving GRCh38 records."""
    canonical = "ENST00000300305"
    tables = _core_tables(tmp_path, [("ENSG00000159216", canonical, "3")])
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh37.p13\n"
        + _gtf_transcript(canonical, "3")
        + _gtf_transcript("alternative", canonical_tag=True)
        + _gtf_transcript("unsupported", chrom="GL000201.1")
        + _gtf_transcript("unnamed").replace('gene_name "RUNX1"; ', "")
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
    assert "Finished loading 2 transcripts" in result.output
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
    """Use GRCh38 canonical tags only when MANE has no selection for a transcript."""
    gtf = tmp_path / "reference.gtf"
    gtf.write_text(
        "#!genome-build GRCh38.p14\n"
        + _gtf_transcript("select", canonical_tag=True)
        + _gtf_transcript("clinical")
        + _gtf_transcript("ensembl", canonical_tag=True)
        + _gtf_transcript("alternative")
        + _gtf_transcript("older", version="2")
        + _gtf_transcript("older-canonical", version="2", canonical_tag=True)
        + _gtf_transcript("unversioned").replace('transcript_version "1"; ', "")
    )
    mane = tmp_path / "mane.txt"
    mane.write_text(
        "Ensembl_nuc\tHGNC_ID\tRefSeq_nuc\tMANE_status\n"
        "select.1\tHGNC:10471\tNM_1\tMANE Select\n"
        "clinical.1\tHGNC:10471\tNM_2\tMANE Plus Clinical\n"
        "older.3\tHGNC:10471\tNM_3\tMANE Select\n"
        "older-canonical.3\tHGNC:10471\tNM_4\tMANE Select\n"
        "unversioned\tHGNC:10471\tNM_5\tMANE Select\n"
    )
    args = ["transcripts", "--genome-build", "38", "--file", str(gtf), "-m", str(mane)]
    result = CliRunner().invoke(cli_load.load, args)
    assert result.exit_code == 0, result.output
    assert {
        r["transcript_id"]: r["mane"] for r in db.transcripts.find({"genome_build": 38})
    } == {
        "select": MANE_SELECT,
        "clinical": MANE_PLUS_CLINICAL,
        "ensembl": ENSEMBL_CANONICAL,
        "alternative": None,
        "older": None,
        "older-canonical": ENSEMBL_CANONICAL,
        "unversioned": None,
    }
    assert db.transcripts.find_one({"transcript_id": "older"})["refseq_id"] is None


def test_grch38_ignores_core_table_selections():
    """Keep untagged GRCh38 transcripts unselected even if a core lookup is passed."""
    gtf = StringIO(_gtf_transcript("untagged"))
    canonical = {CanonicalTranscript("ENSG00000159216", "untagged", "1")}
    (record,) = build_transcripts(gtf, {}, GenomeBuild.HG38, canonical)
    assert record.mane is None


@pytest.mark.parametrize("build", [GenomeBuild.HG37, GenomeBuild.HG38])
def test_unsupported_contigs_are_summarized_once(build, caplog):
    """Skip unsupported contigs and count only transcript rows in the summary."""
    gtf = StringIO(
        _gtf_transcript("supported")
        + _gtf_transcript("first", chrom="GL000201.1")
        + 'GL000201.1\tensembl\texon\t10\t20\t.\t-\t.\ttranscript_id "first"; exon_number "1";\n'
        + _gtf_transcript("second", chrom="GL000231.1")
        + _gtf_transcript("mitochondrial", chrom="MT")
    )
    with caplog.at_level(logging.INFO, logger="gens.load.transcripts"):
        records = build_transcripts(gtf, {}, build, set())

    assert [record.transcript_id for record in records] == [
        "supported",
        "mitochondrial",
    ]
    assert caplog.record_tuples == [
        (
            "gens.load.transcripts",
            logging.INFO,
            "Skipped 2 transcripts on unsupported contigs",
        )
    ]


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
        (
            "38",
            ["--gene-table", "--transcript-table"],
            "--gene-table and --transcript-table are only supported for GRCh37",
        ),
        (
            "38",
            ["--mane", "--gene-table"],
            "--gene-table and --transcript-table are only supported for GRCh37",
        ),
        (
            "38",
            ["--mane", "--transcript-table"],
            "--gene-table and --transcript-table are only supported for GRCh37",
        ),
        (
            "38",
            ["--mane", "--gene-table", "--transcript-table"],
            "--gene-table and --transcript-table are only supported for GRCh37",
        ),
    ],
)
def test_transcripts_requires_build_specific_inputs(
    cli_load, tmp_path, db, build, options, error
):
    """Reject missing or incompatible annotation files before accessing MongoDB."""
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
    """Reject a malformed MANE header before loading GRCh38 transcripts."""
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


@pytest.mark.parametrize("failure", [RuntimeError, KeyboardInterrupt])
def test_interrupted_replacement_preserves_records_and_cache(db, monkeypatch, failure):
    """A partially written batch must leave both builds and their timestamp intact."""
    tr = _build_transcript()
    create_transcripts([tr], db, GenomeBuild.HG38)
    db.transcripts.insert_one({"genome_build": 37, "transcript_id": "other"})
    original = list(db.transcripts.find())
    update = db.updates.find_one()
    stage = db[TRANSCRIPTS_LOADING_COLLECTION]
    insert_many = stage.insert_many

    def interrupt_insert(documents):
        """Interrupt staging after one write succeeds."""
        insert_many(documents[:1])
        raise failure("interrupted import")

    monkeypatch.setattr(stage, "insert_many", interrupt_insert)
    with pytest.raises(failure, match="interrupted import"):
        create_transcripts([tr, tr], db, GenomeBuild.HG38)
    assert list(db.transcripts.find()) == original
    assert db.updates.find_one() == update
    assert TRANSCRIPTS_LOADING_COLLECTION not in db.list_collection_names()


def test_failed_publication_preserves_records_and_cache(db, monkeypatch):
    """A failed final swap must leave the existing reference usable."""
    create_transcripts([_build_transcript()], db, GenomeBuild.HG38)
    original = list(db.transcripts.find())
    update = db.updates.find_one()

    def fail_publish(pipeline):
        """Simulate MongoDB rejecting the staged documents."""
        assert pipeline[-1] == {"$out": TRANSCRIPTS_COLLECTION}
        assert list(db.transcripts.find()) == original
        assert db.updates.find_one() == update
        raise OperationFailure("publication failed")

    monkeypatch.setattr(db[TRANSCRIPTS_LOADING_COLLECTION], "aggregate", fail_publish)
    with pytest.raises(OperationFailure, match="publication failed"):
        create_transcripts([_build_transcript()], db, GenomeBuild.HG38)
    assert list(db.transcripts.find()) == original
    assert db.updates.find_one() == update
    assert TRANSCRIPTS_LOADING_COLLECTION not in db.list_collection_names()


def test_cache_failure_keeps_complete_published_reference(db, monkeypatch):
    """Report a cache error separately from a failed transcript replacement."""
    tr = _build_transcript()
    create_transcripts([tr], db, GenomeBuild.HG38)
    update = db.updates.find_one()

    def fail_update(*args, **kwargs):
        """Reject the timestamp write after the collection swap."""
        raise OperationFailure("cache update failed")

    monkeypatch.setattr(db.updates, "replace_one", fail_update)
    replacement = tr.model_copy(update={"transcript_id": "new"})
    with pytest.raises(ValueError, match="transcripts were published"):
        create_transcripts([replacement], db, GenomeBuild.HG38)
    assert [doc["transcript_id"] for doc in db.transcripts.find()] == ["new"]
    assert db.updates.find_one() == update
    assert TRANSCRIPTS_LOADING_COLLECTION not in db.list_collection_names()


def test_concurrent_import_preserves_active_lock(db):
    """Leave the first importer's staging collection intact on lock contention."""
    active_import = {"_id": "transcript-import"}
    stage = db[TRANSCRIPTS_LOADING_COLLECTION]
    stage.insert_one(active_import)
    with pytest.raises(ValueError, match="A transcript import already owns"):
        create_transcripts([_build_transcript()], db, GenomeBuild.HG38)
    assert stage.find_one() == active_import
    assert db.transcripts.count_documents({}) == 0
