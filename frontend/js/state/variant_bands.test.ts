import { VARIANT_COLORS } from "../constants";
import { parseVariants } from "./data_source";

test.each([
  ["0/1", "het"],
  ["1/0", "het"],
  ["0|1", "het"],
  ["1|0", "het"],
  ["1/1", "hom"],
  ["1|1", "hom"],
] as const)("colors a duplication with genotype %s", (genotype, zygosity) => {
  const [band] = parseVariants([
    {
      document_id: "synthetic",
      start: 1_000,
      end: 8_001_000,
      variant_type: "clinical",
      category: "sv" as VariantCategory,
      sub_category: "dup" as VariantSubCategory,
      genotype,
    },
  ]);
  expect(band.color).toBe(VARIANT_COLORS.dup[zygosity]);
});
