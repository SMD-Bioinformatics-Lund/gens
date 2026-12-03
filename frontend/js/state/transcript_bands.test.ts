import { parseTranscripts } from "./data_source";

test("keeps transcripts with the same gene symbol and endpoints", () => {
  const first: ApiSimplifiedTranscript = {
    record_id: "first",
    name: "GENE1",
    type: "MANE Select",
    start: 100,
    end: 500,
    strand: "+",
    color: null,
    is_protein_coding: true,
    features: [{ feature: "exon", start: 100, end: 130 }],
  };
  const second: ApiSimplifiedTranscript = {
    ...first,
    record_id: "second",
    type: "MANE Plus Clinical",
    features: [{ feature: "exon", start: 100, end: 160 }],
  };

  const bands = parseTranscripts([first, second, first]);

  expect(bands.map((band) => band.id)).toEqual(["first", "second"]);
  expect(bands.map((band) => band.subFeatures[0].end)).toEqual([130, 160]);
});
