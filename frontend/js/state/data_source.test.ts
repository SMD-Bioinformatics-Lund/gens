import { API } from "./api";
import { getRenderDataSource } from "./data_source";

const canonical: ApiSimplifiedTranscript = {
  record_id: "canonical",
  name: "RUNX1",
  type: "Ensembl canonical",
  start: 36160098,
  end: 36421641,
  strand: "-",
  color: null,
  is_protein_coding: true,
  features: [],
};
const alternative = {
  ...canonical,
  record_id: "alternative",
  type: "non-mane",
};
const otherGene = { ...canonical, record_id: "other", name: "OTHER" };

it.each([
  [undefined, ["canonical"]],
  [true, ["canonical", "alternative"]],
] as const)(
  "applies showAllTranscripts=%s to Genes and gene lists",
  async (showAll, ids) => {
    const api = {
      getTranscripts: jest.fn(async (_chrom: string, onlyCanonical: boolean) =>
        onlyCanonical
          ? [canonical, canonical, otherGene]
          : [canonical, alternative, canonical, otherGene],
      ),
      getGeneListGenes: jest.fn(async () => ["RUNX1"]),
    };
    const source = getRenderDataSource(
      api as unknown as API,
      () => "21",
      () => [1, 100],
      () => null,
      showAll,
    );
    expect((await source.getTranscriptBands("21")).map((tr) => tr.id)).toEqual([
      ...ids,
      "other",
    ]);
    expect(
      (await source.getGeneListBands("list", "21")).map((tr) => tr.id),
    ).toEqual(ids);
    expect(api.getTranscripts.mock.calls).toEqual([
      ["21", !showAll],
      ["21", !showAll],
    ]);
  },
);
