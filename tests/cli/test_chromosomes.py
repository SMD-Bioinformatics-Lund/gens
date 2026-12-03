import json
import logging
from pathlib import Path
from types import ModuleType

import mongomock
import pytest
from click.testing import CliRunner
from pydantic import TypeAdapter

from gens.db.collections import CHROMSIZES_COLLECTION
from gens.models.genomic import DnaStrand, GenomeBuild

LOG = logging.getLogger(__name__)


@pytest.mark.parametrize("assembly", [None, "GRCh38.p14"])
def test_load_chromosomes_from_file(
    cli_load: ModuleType,
    tmp_path: Path,
    db: mongomock.Database,
    assembly: str | None,
):

    # Assembly data retrieved from: http://rest.ensembl.org/info/assembly/homo_sapiens?bands=true&content-type=json&synonyms=true
    # The centromeres can be retrieved from: https://www.ebi.ac.uk/ena/browser/api/embl/CM000663

    assembly_data = {
        "top_level_region": [
            {
                "name": "1",
                "length": 10,
                "coord_system": "chromosome",
                "synonyms": [{"dbname": "INSDC", "name": "CM000663.2"}],
                "centromere": {
                    "start": 3,
                    "end": 5,
                },
                "bands": [
                    {
                        "id": "p11.1",
                        "stain": "acen",
                        "start": 1,
                        "end": 2,
                        "strand": "0",
                    },
                    {
                        "id": "p11.2",
                        "stain": "gvar",
                        "start": 4,
                        "end": 5,
                        "strand": "0",
                    },
                ],
            },
            {
                "name": "X",
                "length": 8,
                "coord_system": "chromosome",
                "synonyms": [
                    {"dbname": "UCSC", "name": "chrX"},
                    {"dbname": "INSDC", "name": "CM000685.2"},
                ],
                "centromere": {
                    "start": 2,
                    "end": 4,
                },
                "bands": [
                    {
                        "id": "p11.1",
                        "stain": "acen",
                        "start": 1,
                        "end": 3,
                        "strand": "0",
                    },
                    {
                        "id": "p11.2",
                        "stain": "gvar",
                        "start": 4,
                        "end": 6,
                        "strand": "0",
                    },
                ],
            },
            {"name": "MT", "length": 5, "coord_system": "chromosome"},
        ],
        "karyotype": ["1", "X", "MT"],
    }

    if assembly is not None:
        assembly_data["assembly_name"] = assembly

    json_file = tmp_path / "assembly.json"
    json_file.write_text(json.dumps(assembly_data))

    cli_load.chromosomes.callback(
        genome_build=GenomeBuild(38),
        file=json_file,
        timeout=1,
    )

    chrom_coll = db.get_collection(CHROMSIZES_COLLECTION)

    assert chrom_coll.count_documents({}) == 2

    rec = chrom_coll.find_one({})
    LOG.debug(rec)

    assert rec is not None
    assert rec["chrom"] == "1"
    assert rec["genome_build"] == 38
    assert rec["size"] == 10
    assert rec["centromere"] == {"start": 3, "end": 5}
    assert len(rec["bands"]) == 2
    assert rec["bands"][0]["id"] == "p11.1"
    assert rec["bands"][0]["stain"] == "acen"
    assert rec["bands"][0]["start"] == 1
    assert rec["bands"][0]["end"] == 2


@pytest.mark.parametrize("field", ["assembly_name", "default_coord_system_version"])
def test_load_chromosomes_rejects_mismatched_build_before_db_setup(
    cli_load: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    field: str,
) -> None:
    def unexpected_db_access(_collections):
        pytest.fail("The chromosome loader accessed the DB for a mismatched assembly")

    monkeypatch.setattr(cli_load.cli_db, "get_cli_db", unexpected_db_access)
    json_file = tmp_path / "assembly.json"
    json_file.write_text(json.dumps({field: "GRCh38.p14"}))

    result = CliRunner().invoke(
        cli_load.chromosomes, ["--genome-build", "37", "--file", str(json_file)]
    )

    assert result.exit_code == 2
    assert "Chromosome file declares GRCh38.p14. Expected GRCh37." in result.output


@pytest.mark.parametrize(
    ("legacy_value", "expected"),
    [
        (True, DnaStrand.FOR),
        (False, DnaStrand.REV),
        (1, DnaStrand.FOR),
        ("+", DnaStrand.FOR),
        (-1, DnaStrand.REV),
        ("-", DnaStrand.REV),
        (0, DnaStrand.UNKNOWN),
        (".", DnaStrand.UNKNOWN),
        (None, DnaStrand.UNKNOWN),
    ],
)
def test_dna_strand_legacy_values_are_coerced(
    legacy_value: bool | int | str | None, expected: DnaStrand
) -> None:
    adapter = TypeAdapter(DnaStrand)
    assert adapter.validate_python(legacy_value) == expected
