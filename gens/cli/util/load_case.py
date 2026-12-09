from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from typing import Literal

import click
import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from gens.models.genomic import GenomeBuild
from gens.models.sample import SampleSex


class YamlConfigModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CaseSampleAnnotationConfig(YamlConfigModel):
    file: Path
    name: str
    format: Literal["bed", "tsv"] = "bed"


class CaseSampleConfig(YamlConfigModel):
    sample_id: str
    baf: Path
    coverage: Path
    sample_type: str | None = None
    sex: SampleSex | None = None
    meta_files: list[Path] = Field(default_factory=list)
    sample_annotations: list[CaseSampleAnnotationConfig] = Field(default_factory=list)


class CaseLoadConfig(YamlConfigModel):
    case_id: str
    display_case_id: str | None = None
    genome_build: GenomeBuild
    samples: list[CaseSampleConfig]


def _format_repeated_names(names: Iterable[str]) -> str:
    """List repeated names as quoted, comma-separated values for CLI errors."""
    return ", ".join(repr(name) for name, count in Counter(names).items() if count > 1)


def load_case_config(config_file: Path) -> CaseLoadConfig:
    if not config_file.is_file():
        raise click.UsageError(f"Case config {config_file} must be a file")

    try:
        with open(config_file, encoding="utf-8") as config_fh:
            raw_config = yaml.safe_load(config_fh)
    except yaml.YAMLError as err:
        raise click.UsageError(
            f"Failed to parse YAML file {config_file}: {err}"
        ) from err

    if not isinstance(raw_config, dict):
        raise click.UsageError("Case YAML must contain a top-level mapping")

    try:
        case_config = CaseLoadConfig.model_validate(raw_config)
    except ValidationError as err:
        raise click.UsageError(f"Invalid case YAML: {err}") from err

    if len(case_config.samples) == 0:
        raise click.UsageError("Case YAML must define at least one sample")

    duplicate_samples = _format_repeated_names(
        sample.sample_id for sample in case_config.samples
    )
    if duplicate_samples:
        raise click.UsageError(
            f"Case YAML repeats sample IDs {duplicate_samples}. "
            "List each sample ID only once."
        )

    for sample in case_config.samples:
        duplicate_tracks = _format_repeated_names(
            annotation.name for annotation in sample.sample_annotations
        )
        if duplicate_tracks:
            raise click.UsageError(
                f"Case YAML repeats annotation track names {duplicate_tracks} "
                f"for sample {sample.sample_id!r}. List each track name only once per sample."
            )

    return case_config
