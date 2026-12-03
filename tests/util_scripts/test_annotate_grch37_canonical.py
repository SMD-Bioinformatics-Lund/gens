import gzip
from pathlib import Path

from utils import annotate_grch37_canonical


def test_annotate_grch37_canonical(tmp_path, monkeypatch, capsys):
    gene_id = "ENSG00000000001"
    canonical_id = "ENST00000000001"
    alternative_id = "ENST00000000002"
    gene_table = tmp_path / "gene.txt"
    gene_table.write_text("\t".join(["1", *([""] * 11), "20", gene_id]) + "\n")
    transcript_table = tmp_path / "transcript.txt"
    transcript_table.write_text(
        "\t".join(["20", "1", *([""] * 12), canonical_id, "3"])
        + "\n"
        + "\t".join(["21", "1", *([""] * 12), alternative_id, "1"])
        + "\n"
    )
    header = "#!genome-build GRCh37.p13\n"
    attributes = f'gene_id "{gene_id}"; transcript_id "{canonical_id}";'
    canonical = f'21\thavana\ttranscript\t10\t20\t.\t+\t.\t{attributes} transcript_version "3"; tag "basic";\n'
    alternative = canonical.replace(canonical_id, alternative_id)
    other_version = canonical.replace(
        'transcript_version "3"', 'transcript_version "2"'
    )
    exon = canonical.replace("\ttranscript\t", "\texon\t")
    gtf = tmp_path / "input.gtf.gz"
    with gzip.open(gtf, "wt") as source:
        source.write(header + canonical + alternative + other_version + exon)

    def download_transcript_table(url: str, directory: Path) -> Path:
        assert url == annotate_grch37_canonical.INPUT_URLS["transcript_table"]
        return transcript_table

    monkeypatch.setattr(
        annotate_grch37_canonical, "download_input", download_transcript_table
    )
    options = ["--gene-table", str(gene_table), "--download"]
    output = tmp_path / "output.gtf"
    annotate_grch37_canonical.main(options + ["--gtf", str(gtf), "-o", str(output)])

    tagged = canonical.rstrip("\n") + ' tag "Ensembl_canonical";\n'
    expected = header + tagged + alternative + other_version + exon
    assert output.read_text() == expected
    assert "added 1 tags" in capsys.readouterr().out

    repeated = tmp_path / "repeated.gtf.gz"
    annotate_grch37_canonical.main(
        options + ["--gtf", str(output), "-o", str(repeated)]
    )
    with gzip.open(repeated, "rt") as source:
        assert source.read() == expected
    assert "added 0 tags" in capsys.readouterr().out
