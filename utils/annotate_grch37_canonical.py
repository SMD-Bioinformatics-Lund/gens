#!/usr/bin/env python3
"""Add Ensembl GRCh37 canonical transcript tags to a release 87 GTF."""

from __future__ import annotations

import argparse
import gzip
import os
import re
import shutil
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Optional, TextIO
from urllib.request import urlopen

RELEASE_URL = "https://ftp.ensembl.org/pub/grch37/release-87"
CORE_URL = f"{RELEASE_URL}/mysql/homo_sapiens_core_87_37"
INPUT_URLS = {
    "gtf": f"{RELEASE_URL}/gtf/homo_sapiens/Homo_sapiens.GRCh37.87.gtf.gz",
    "gene_table": f"{CORE_URL}/gene.txt.gz",
    "transcript_table": f"{CORE_URL}/transcript.txt.gz",
}
CANONICAL_TAG = 'tag "Ensembl_canonical"'
TRANSCRIPT_ATTRIBUTES = re.compile(
    r'(?:^|;)\s*(gene_id|transcript_id|transcript_version)\s+"([^"]+)"'
)


def open_text(path: Path, mode: str = "rt", encoding: str = "utf-8") -> TextIO:
    if path.suffix == ".gz":
        return gzip.open(path, mode, encoding=encoding, newline="")
    return path.open(mode, encoding=encoding, newline="")


def read_canonical_transcripts(
    gene_table: Path, transcript_table: Path
) -> set[tuple[str, str, str]]:
    """Join the release 87 core dumps using internal transcript IDs."""
    genes_by_canonical_id = {}
    with open_text(gene_table, encoding="latin-1") as genes:
        for line in genes:
            fields = line.rstrip("\r\n").split("\t")
            # gene_id, canonical_transcript_id, and stable_id in the gene schema
            genes_by_canonical_id[fields[12]] = (fields[0], fields[13])

    canonical = set()
    with open_text(transcript_table, encoding="latin-1") as transcripts:
        for line in transcripts:
            fields = line.rstrip("\r\n").split("\t")
            gene = genes_by_canonical_id.get(fields[0])
            if gene is None:
                continue
            gene_id, gene_stable_id = gene
            if fields[1] != gene_id:
                raise ValueError("The gene and transcript tables do not agree")
            # stable_id and version in the transcript schema
            canonical.add((gene_stable_id, fields[14], fields[15]))
    return canonical


def annotate_gtf(
    source: TextIO, output: TextIO, canonical: set[tuple[str, str, str]]
) -> tuple[int, int]:
    """Tag matching transcript rows and preserve all other GTF records."""
    matched = tagged = 0
    for line in source:
        if line.startswith(("#!genome-build ", "#!genome-version ")):
            build = line.split()[1].split(".")[0]
            if build != "GRCh37":
                raise ValueError(f"Expected a GRCh37 GTF, found {build}")
        if not line.startswith("#"):
            fields = line.split("\t", 8)
            if len(fields) == 9 and fields[2] == "transcript":
                attributes = dict(TRANSCRIPT_ATTRIBUTES.findall(fields[8]))
                key = (
                    attributes.get("gene_id", ""),
                    attributes.get("transcript_id", ""),
                    attributes.get("transcript_version", ""),
                )
                if key in canonical:
                    matched += 1
                    if CANONICAL_TAG not in fields[8]:
                        attributes_text = fields[8].rstrip("\r\n")
                        ending = fields[8][len(attributes_text) :]
                        attributes_text = attributes_text.rstrip().rstrip(";")
                        fields[8] = f"{attributes_text}; {CANONICAL_TAG};{ending}"
                        line = "\t".join(fields)
                        tagged += 1
        output.write(line)
    return matched, tagged


def download_input(url: str, directory: Path) -> Path:
    path = directory / url.rsplit("/", 1)[-1]
    print(f"Downloading {url}", file=sys.stderr)
    with urlopen(url, timeout=60) as response, path.open("wb") as target:
        shutil.copyfileobj(response, target)
    return path


def main(argv: Optional[list[str]] = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gtf", type=Path, help="Ensembl GRCh37 release 87 GTF")
    parser.add_argument("--gene-table", type=Path, help="Ensembl core gene.txt[.gz]")
    parser.add_argument(
        "--transcript-table", type=Path, help="Ensembl core transcript.txt[.gz]"
    )
    parser.add_argument(
        "--download", action="store_true", help="Download omitted release 87 inputs"
    )
    parser.add_argument(
        "-o", "--output", type=Path, required=True, help="New GTF or GTF.gz file"
    )
    args = parser.parse_args(argv)
    missing = [name for name in INPUT_URLS if getattr(args, name) is None]
    if missing and not args.download:
        options = ", ".join("--" + name.replace("_", "-") for name in missing)
        parser.error(f"provide {options} or use --download")
    if args.output.exists() or args.output.is_symlink():
        parser.error(f"output already exists: {args.output}")

    try:
        with TemporaryDirectory(dir=args.output.parent) as temp:
            directory = Path(temp)
            for name in missing:
                setattr(args, name, download_input(INPUT_URLS[name], directory))
            canonical = read_canonical_transcripts(
                args.gene_table, args.transcript_table
            )
            # Use a separate directory so the output name can match an input name.
            temporary_output = directory / "output" / args.output.name
            temporary_output.parent.mkdir()
            with open_text(args.gtf) as source, open_text(
                temporary_output, "wt"
            ) as output:
                matched, tagged = annotate_gtf(source, output, canonical)
            # Publish the completed file without overwriting a concurrent output.
            os.link(temporary_output, args.output)
    except (OSError, EOFError, ValueError, IndexError) as error:
        parser.exit(1, f"Error preparing GRCh37 GTF: {error}\n")

    print(f"Matched {matched:,} canonical transcripts and added {tagged:,} tags.")


if __name__ == "__main__":
    main()
