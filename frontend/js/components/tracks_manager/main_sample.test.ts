import { GensSession } from "../../state/gens_session";
import { Tracks } from "../../state/session_helpers/session_tracks";
import { BandTrack } from "../tracks/band_track";
import { DotTrack } from "../tracks/dot_track";
import { ChromosomeView } from "./chromosome_view";
import { createOverviewTrack } from "./utils";
import * as trackFactories from "./utils/create_tracks";

const proband = { caseId: "demo", sampleId: "proband", genomeBuild: 37 };
const parent = { caseId: "demo", sampleId: "parent", genomeBuild: 37 };

function fakeTrack(getData: () => Promise<unknown>) {
  return Object.assign(document.createElement("div"), {
    initialize: () => {},
    render: () => getData(),
  });
}

afterEach(() => {
  document.body.replaceChildren();
  jest.restoreAllMocks();
});

test("uses the current main sample for coverage and annotations after switching", async () => {
  jest
    .spyOn(trackFactories, "getDotTrack")
    .mockImplementation(
      (_session, _getSettings, getData) =>
        fakeTrack(getData) as unknown as DotTrack,
    );
  jest
    .spyOn(trackFactories, "getBandTrack")
    .mockImplementation(
      (_session, _source, _settings, getData) =>
        fakeTrack(getData) as unknown as BandTrack,
    );

  let mainSample = proband;
  const session = {
    getMainSample: () => mainSample,
    getSamples: () => [proband, parent],
    getDisplaySampleLabel: (sample: Sample) => sample.sampleId,
    getDisplayCaseLabel: (caseId: string) => caseId,
    chromTracks: new Tracks([]),
    pos: { getChromSize: () => 100 },
    profile: { getCoverageRange: () => [-3, 3] },
  } as unknown as GensSession;
  const getCovData = jest.fn().mockResolvedValue([]);
  const getSampleAnnotationBands = jest.fn().mockResolvedValue([]);
  const getSampleAnnotSources = jest.fn((sample: Sample) =>
    Promise.resolve([{ id: sample.sampleId, name: "ROH" }]),
  );
  const view = new ChromosomeView();
  document.body.appendChild(view);
  await view.initialize(session, {
    getCovData,
    getSampleAnnotationBands,
    getSampleAnnotSources,
  } as unknown as RenderDataSource);

  let finishParentLoad: (sources: { id: string; name: string }[]) => void;
  getSampleAnnotSources.mockImplementationOnce(
    () => new Promise((resolve) => (finishParentLoad = resolve)),
  );
  mainSample = parent;
  const slowRender = view.render({ mainSampleChanged: true });
  mainSample = proband;
  await view.render({});
  finishParentLoad([{ id: "parent", name: "ROH" }]);
  await slowRender;
  expect(session.chromTracks.get("chr-cov-1").sample).toBe(proband);
  expect(session.chromTracks.hasTrack("parent-1")).toBe(false);

  getCovData.mockClear();
  getSampleAnnotationBands.mockClear();
  mainSample = parent;
  await view.render({});
  expect(view.shadowRoot.querySelector("#sample-label").textContent).toContain(
    "parent",
  );
  expect(getCovData).toHaveBeenCalledWith(parent, "1", [1, 100]);
  expect(getCovData.mock.calls.every(([sample]) => sample === parent)).toBe(
    true,
  );
  expect(getSampleAnnotationBands).toHaveBeenCalledWith("parent", "1");
  expect(
    getSampleAnnotationBands.mock.calls.every(([id]) => id === "parent"),
  ).toBe(true);
});

test("keeps the overview sample label bound to the sample requested", async () => {
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  let mainSample = proband;
  let finishFetch: (dots: Record<string, RenderDot[]>) => void;
  const getData = jest.fn(
    (_sample: Sample) =>
      new Promise<Record<string, RenderDot[]>>((resolve) => {
        finishFetch = resolve;
      }),
  );
  const session = {
    getMainSample: () => mainSample,
    getDisplaySampleLabel: (sample: Sample) => sample.sampleId,
    pos: { getXRange: () => [1, 100], getChromosome: () => "1" },
  } as unknown as GensSession;
  const overview = createOverviewTrack(
    "coverage",
    "Coverage",
    getData,
    [-3, 3],
    { "1": 100 },
    () => {},
    session,
    { label: "Coverage", range: [-3, 3], hideLabelOnCollapse: false },
  );

  const request = overview.getRenderData();
  mainSample = parent;
  const dots = { "1": [{ x: 10, y: -1, color: "black" }] };
  finishFetch(dots);

  expect(getData).toHaveBeenCalledWith(proband);
  await expect(request).resolves.toMatchObject({
    sampleLabel: "proband",
    dotsPerChrom: dots,
  });
});
