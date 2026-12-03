import asyncio
from http import HTTPStatus

import mongomock
import pytest
from fastapi import HTTPException

from gens.adapters.null import NullInterpretationAdapter
from gens.adapters.scout import ScoutMongoAdapter
from gens.models.genomic import Chromosome, GenomeBuild, VariantCategory
from gens.routes.annotations import get_variants


@pytest.mark.parametrize(
    ("scout_case", "expected_status", "expected_count"),
    [
        ({"genome_build": "37"}, HTTPStatus.OK, 1),
        ({"genome_build": 37}, HTTPStatus.OK, 1),
        ({"genome_build": "38"}, HTTPStatus.CONFLICT, 0),
        ({}, HTTPStatus.CONFLICT, 0),
        (None, HTTPStatus.OK, 0),
    ],
)
def test_variant_route_requires_matching_scout_case_build(
    db: mongomock.Database,
    scout_case: dict[str, int | str] | None,
    expected_status: HTTPStatus,
    expected_count: int,
) -> None:
    if scout_case is not None:
        db.case.insert_one({"_id": "demo-case", **scout_case})
    db.variant.insert_one(
        {
            "document_id": "demo-variant",
            "case_id": "demo-case",
            "category": "sv",
            "chromosome": "1",
            "position": 1000,
            "end": 2000,
            "variant_type": "clinical",
            "sub_category": "dup",
            "samples": [{"sample_id": "demo-sample", "genotype_call": "0/1"}],
        }
    )

    request = get_variants(
        sample_id="demo-sample",
        case_id="demo-case",
        chromosome=Chromosome("1"),
        genome_build=GenomeBuild.HG37,
        adapter=ScoutMongoAdapter(db),
        category=VariantCategory.SINGLE_VAR,
        rank_score_threshold=None,
        sub_categories=None,
    )

    if expected_status == HTTPStatus.CONFLICT:
        with pytest.raises(HTTPException) as exc_info:
            asyncio.run(request)
        assert exc_info.value.status_code == expected_status
        assert "Gens requested GRCh37" in exc_info.value.detail
    else:
        assert len(asyncio.run(request)) == expected_count


def test_variant_route_preserves_disabled_integration() -> None:
    result = asyncio.run(
        get_variants(
            sample_id="demo-sample",
            case_id="demo-case",
            chromosome=Chromosome("1"),
            genome_build=GenomeBuild.HG37,
            adapter=NullInterpretationAdapter(),
            category=VariantCategory.SINGLE_VAR,
            rank_score_threshold=None,
            sub_categories=None,
        )
    )
    assert result == []
