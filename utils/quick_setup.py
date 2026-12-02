#!/usr/bin/env python3


import argparse
import logging
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

import requests

DESCRIPTION = """
Quickly setup the database

1. Load chromosomes (requires internet connection)
2. Load transcripts (downloads missing GTF and build-specific reference files into the annotations folder)
3. Load annotations (*.bed and *.aed files in the annotations folder)
4. Load samples     (matched on pattern *.cov.bed.gz and *.baf.bed.gz in the samples folder)
"""


LOG = logging.getLogger("quick_setup")
logging.basicConfig(level=logging.INFO)


def main(
    samples_dir: Path,
    annot_dir: Path,
    mane_version: float | None,
    transcripts_version: int | None,
    load_chromosomes: bool,
    genome_build: int = 38,
):
    if load_chromosomes:
        load_chr_cmd = [
            "gens",
            "load",
            "chromosomes",
            "--genome-build",
            genome_build,
        ]
        run_command(load_chr_cmd)

    if transcripts_version and (genome_build == 37 or mane_version):
        transcript_args = get_transcript_args(
            annot_dir, mane_version, transcripts_version, genome_build
        )
        run_command(
            ["gens", "load", "transcripts", "-b", str(genome_build), *transcript_args]
        )

    samples = find_samples(samples_dir)
    LOG.info("Found %s samples", len(samples))
    for sample in samples:
        LOG.info(f"  {sample}")
        load_sample_cmd = [
            "gens",
            "load",
            "sample",
            "--sample-id",
            sample.sample_id,
            "--case-id",
            sample.case_id,
            "--genome-build",
            genome_build,
            "--baf",
            sample.baf,
            "--coverage",
            sample.cov,
        ]
        run_command(load_sample_cmd)

    annotation_files = find_annotations(annot_dir)
    LOG.info("Found %s annotation files", len(annotation_files))
    for annot_file in annotation_files:
        LOG.info(f"  {annot_file}")
        load_annot_cmd = [
            "gens",
            "load",
            "annotations",
            "--file",
            annot_file,
            "--genome-build",
            genome_build,
        ]
        run_command(load_annot_cmd)


def run_command(cmd: list[str]):
    cmd_str = [str(c) for c in cmd]
    LOG.info("Executing command: %s", " ".join(cmd_str))
    result = subprocess.run(cmd_str, check=True, capture_output=True, text=True)
    LOG.info(result.stdout)
    LOG.error(result.stderr)


def get_transcript_args(
    annot_dir: Path,
    mane_version: float | None,
    transcripts_version: int,
    genome_build: int,
) -> list[str]:
    ensembl = "https://ftp.ensembl.org/pub"
    if genome_build == 37:
        if transcripts_version != 87:
            raise ValueError("GRCh37 requires Ensembl release 87")
        release = f"{ensembl}/grch37/release-87"
        core = f"{release}/mysql/homo_sapiens_core_87_37"
        selection = {
            "--gene-table": f"{core}/gene.txt.gz",
            "--transcript-table": f"{core}/transcript.txt.gz",
        }
    else:
        release = f"{ensembl}/release-{transcripts_version}"
        mane = f"https://ftp.ncbi.nlm.nih.gov/refseq/MANE/MANE_human/release_{mane_version}"
        selection = {"--mane": f"{mane}/MANE.GRCh38.v{mane_version}.summary.txt.gz"}

    gtf = f"Homo_sapiens.GRCh{genome_build}.{transcripts_version}.gtf.gz"
    urls = {"--file": f"{release}/gtf/homo_sapiens/{gtf}", **selection}
    annot_dir.mkdir(parents=True, exist_ok=True)
    args = []
    for option, url in urls.items():
        path = annot_dir / url.rsplit("/", 1)[1]
        if not path.exists():
            LOG.info("Downloading %s", url)
            response = requests.get(url, timeout=60)
            response.raise_for_status()
            path.write_bytes(response.content)
        args.extend([option, str(path)])
    return args


@dataclass
class SampleSet:
    """Store set of files related to a sample"""

    case_id: str
    sample_id: str
    cov: Path
    cov_tbi: Path
    baf: Path
    baf_tbi: Path
    overview: Path | None

    def __str__(self):
        rows = [
            f"case_id: {self.case_id}",
            f"sample_id: {self.sample_id}",
            f"cov: {self.cov}",
            f"baf: {self.baf}",
            f"overview: {self.overview}",
        ]
        return ", ".join(rows)


def find_annotations(annotations_dir: Path) -> list[Path]:
    aed_files = list(annotations_dir.glob("*.aed"))
    LOG.info("Found %s AED files in %s", len(aed_files), annotations_dir)
    bed_files = list(annotations_dir.glob("*.bed"))
    LOG.info("Found %s BED files in %s", len(bed_files), annotations_dir)

    return aed_files + bed_files


def find_samples(
    samples_dir: Path, cov_suffix: str = ".cov.bed.gz", baf_suffix: str = ".baf.bed.gz"
) -> list[SampleSet]:
    cov_pattern = re.compile(r"^(?P<id>.+)\.cov\.bed\.gz$")

    samples = []

    for cov_file in samples_dir.glob(f"*{cov_suffix}"):
        match = cov_pattern.match(cov_file.name)
        if match:
            file_id = match.group("id")
            cov_tbi = Path(str(cov_file) + ".tbi")
            if not cov_tbi.exists():
                LOG.warning("%s does not exist", cov_tbi)
                continue

            baf = samples_dir / f"{file_id}{baf_suffix}"
            if not baf.exists():
                LOG.warning("Missing BAF file %s", baf)
                continue

            baf_tbi = Path(str(baf) + ".tbi")
            if not baf_tbi.exists():
                LOG.warning("Missing BAF TBI file %s", baf_tbi)
                continue

            overview = samples_dir / f"{file_id}.overview.json.gz"

            if not overview.exists():
                LOG.info("Missing overview file %s", overview)
            sample = SampleSet(
                file_id, file_id, cov_file, cov_tbi, baf, baf_tbi, overview
            )
            samples.append(sample)
    return samples


def parse_arguments():
    parser = argparse.ArgumentParser(description=DESCRIPTION)
    parser.add_argument(
        "--samples_dir",
        type=str,
        help="The folder containing the dump files.",
        required=True,
    )
    parser.add_argument(
        "--annotations_dir",
        type=str,
        help="The folder containing the annotations.",
        required=True,
    )
    parser.add_argument(
        "--build", type=int, choices=[37, 38], help="Genome build.", default=38
    )
    parser.add_argument(
        "--mane_version",
        type=float,
        default=1.4,
        help="GRCh38 MANE summary version",
    )
    parser.add_argument(
        "--transcripts_version",
        type=int,
        help="Ensembl GTF release (default 87 for GRCh37, 113 for GRCh38)",
    )
    parser.add_argument("--load_chromosomes", action="store_true")
    args = parser.parse_args()
    if args.transcripts_version is None:
        args.transcripts_version = 87 if args.build == 37 else 113
    return args


if __name__ == "__main__":
    args = parse_arguments()
    main(
        Path(args.samples_dir),
        Path(args.annotations_dir),
        args.mane_version,
        args.transcripts_version,
        args.load_chromosomes,
        args.build,
    )
