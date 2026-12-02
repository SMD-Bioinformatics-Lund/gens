import mongomock

from gens.adapters.scout import ScoutMongoAdapter
from gens.models.genomic import GenomicRegion, VariantCategory


def test_scout_returns_duplications_with_alt_genotypes_for_the_requested_sample(
    db: mongomock.Database,
) -> None:
    alt_calls = ["0/1", "1/0", "1/1", "0|1", "1|0", "1|1"]
    for call in [*alt_calls, "0/0", "0|0", "./.", "0|.", None]:
        db.variant.insert_one(
            {
                "document_id": f"synthetic-{call}",
                "case_id": "demo-case",
                "category": "sv",
                "chromosome": "1",
                "start": 1_000,
                "end": 8_001_000,
                "variant_type": "clinical",
                "sub_category": "dup",
                "samples": [
                    {"sample_id": "demo-a", "genotype_call": call},
                    {"sample_id": "demo-b", "genotype_call": "1/1"},
                ],
            }
        )

    region = GenomicRegion(chromosome="1", start=1, end=None)
    variants = ScoutMongoAdapter(db).get_variants(
        "demo-case", "demo-a", region, VariantCategory.SINGLE_VAR
    )

    assert {variant.genotype for variant in variants} == set(alt_calls)
