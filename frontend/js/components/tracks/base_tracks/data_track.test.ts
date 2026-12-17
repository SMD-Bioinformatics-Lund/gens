import { DotTrack } from "../dot_track";

const olderData = { dots: [{ x: 10, y: 1, color: "black" }] };
const newerData = { dots: [{ x: 10, y: 2, color: "black" }] };

function pendingData() {
  let resolve: (data: DotTrackData) => void;
  const promise = new Promise<DotTrackData>((done) => {
    resolve = done;
  });
  return { promise, resolve };
}

function createTrack(...responses: Promise<DotTrackData>[]) {
  const settings: DataTrackSettings = {
    trackId: "coverage",
    trackLabel: "Coverage",
    trackType: "dot-cov",
    height: { collapsedHeight: 40 },
    showLabelWhenCollapsed: false,
    isExpanded: false,
    isHidden: false,
  };
  const getRenderData = jest.fn<Promise<DotTrackData>, []>();
  for (const response of responses) {
    getRenderData.mockReturnValueOnce(response);
  }

  const track = new DotTrack(
    settings.trackId,
    settings.trackLabel,
    settings.trackType,
    () => settings,
    () => {},
    () => [1, 100],
    getRenderData,
    () => {},
    () => false,
    () => [],
  );
  jest.spyOn(track, "renderLoading").mockImplementation(() => {});
  const draw = jest.spyOn(track, "draw").mockImplementation(() => {});
  document.body.appendChild(track);
  return { track, draw, settings };
}

beforeEach(() => {
  jest.useFakeTimers();
  jest.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});

afterEach(() => {
  document.body.replaceChildren();
  jest.useRealTimers();
  jest.restoreAllMocks();
});

test("redraws with newer data after an older response finishes last", async () => {
  const older = pendingData();
  const newer = pendingData();
  const { track, draw } = createTrack(older.promise, newer.promise);

  await track.render({ reloadData: true });
  await jest.advanceTimersByTimeAsync(50);
  await track.render({ reloadData: true });
  await jest.advanceTimersByTimeAsync(50);
  newer.resolve(newerData);
  await newer.promise;
  older.resolve(olderData);
  await older.promise;

  await track.render({ resized: true });

  expect(draw.mock.calls).toEqual([[newerData], [newerData]]);
});

test("skips an obsolete response while a newer load is scheduled", async () => {
  const older = pendingData();
  const newer = pendingData();
  const { track, draw } = createTrack(
    Promise.resolve(olderData),
    older.promise,
    newer.promise,
  );

  await track.render({});
  await jest.advanceTimersByTimeAsync(50);
  draw.mockClear();
  await track.render({ reloadData: true });
  await jest.advanceTimersByTimeAsync(50);

  await track.render({ reloadData: true });
  older.resolve(olderData);
  await older.promise;
  await track.render({ resized: true });

  expect(draw).not.toHaveBeenCalled();
  await jest.advanceTimersByTimeAsync(50);
  newer.resolve(newerData);
  await newer.promise;
  expect(draw.mock.calls).toEqual([[newerData]]);
});

test("refreshes a hidden track when shown after a reload was requested", async () => {
  const { track, draw, settings } = createTrack(
    Promise.resolve(olderData),
    Promise.resolve(newerData),
  );

  await track.render({});
  await jest.advanceTimersByTimeAsync(50);
  draw.mockClear();
  settings.isHidden = true;
  await track.render({ reloadData: true });
  settings.isHidden = false;
  await track.render({});

  expect(draw).not.toHaveBeenCalled();
  await jest.advanceTimersByTimeAsync(50);
  expect(draw.mock.calls).toEqual([[newerData]]);
});
