import { getOverlapInfo } from "../util/expand_track_utils";
import { parseTranscripts } from "./data_source";

const select: ApiSimplifiedTranscript = {
  record_id: "select",
  name: "GENE1",
  type: "MANE Select",
  start: 100,
  end: 500,
  strand: "+",
  color: null,
  is_protein_coding: true,
  features: [{ feature: "exon", start: 100, end: 130 }],
};
const plus: ApiSimplifiedTranscript = {
  ...select,
  record_id: "plus",
  type: "MANE Plus Clinical",
  features: [{ feature: "exon", start: 100, end: 160 }],
};

test("labels overlapping MANE transcripts separately even with identical endpoints", () => {
  const bands = parseTranscripts([select, plus, select]);

  expect(bands.map((band) => band.id)).toEqual(["select", "plus"]);
  expect(bands.map((band) => band.subFeatures[0].end)).toEqual([130, 160]);
  const labels = ["GENE1 (MANE Select)", "GENE1 (MANE Plus Clinical)"];
  expect(bands.map((band) => band.label)).toEqual(labels);
  expect(bands.map((band) => band.hoverInfo)).toEqual(labels);
  expect(getOverlapInfo(bands).numberLanes).toBe(2);
});

test("keeps plain gene labels for Ensembl canonical and unpaired MANE Select transcripts", () => {
  const bands = parseTranscripts([
    plus,
    { ...select, record_id: "canonical", type: "Ensembl canonical" },
    { ...select, name: "GENE2" },
  ]);

  expect(bands.map((band) => band.label)).toEqual([
    "GENE1 (MANE Plus Clinical)",
    "GENE1",
    "GENE2",
  ]);
});
