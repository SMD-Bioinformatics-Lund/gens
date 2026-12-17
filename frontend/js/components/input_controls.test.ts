import { SEARCH_TOOLTIP_DURATION_MS } from "../constants";
import { GensSession } from "../state/gens_session";
import { SessionPosition } from "../state/session_helpers/session_position";
import { InputControls } from "./input_controls";

const match = { chromosome: "2", start: 5000, end: 6000 };

function setup(overview = false) {
  const pos = new SessionPosition(
    "1",
    1,
    2000,
    { "1": 2000, "2": 10000 } as Record<Chromosome, number>,
    {} as Record<Chromosome, ChromosomeInfo>,
  );
  const session = {
    pos,
    getGensBaseURL: () => "/",
    getMarkerModeOn: () => false,
    getChromViewActive: () => overview,
    toggleChromViewActive: () => {
      overview = !overview;
    },
  } as GensSession;
  const controls = new InputControls();
  const viewer = document.createElement("div");
  viewer.tabIndex = -1;
  document.body.append(controls, viewer);
  const search = jest.fn<Promise<ApiSearchResult | null>, [string]>();
  const noop = () => {};
  controls.initialize(
    session,
    noop,
    noop,
    noop,
    noop,
    noop,
    search,
    () => viewer.focus(),
    (settings) => controls.render(settings),
    false,
  );
  controls.render({});
  const input = controls.querySelector("input");
  const button = controls.querySelector<HTMLButtonElement>("#search");
  const status = controls.querySelector('[role="status"]');
  return { controls, pos, search, input, button, status, viewer, session };
}

afterEach(() => {
  document.body.replaceChildren();
  jest.useRealTimers();
});

test("a search submitted with Enter survives the first viewer render", async () => {
  jest.useFakeTimers();
  const { controls, search, input, button, status, viewer } = setup();
  search.mockResolvedValue(match);
  input.value = "DEMO";
  input.dispatchEvent(
    new KeyboardEvent("keydown", { key: "Enter", bubbles: true }),
  );
  controls.render({ reloadData: true, resized: true });
  expect(input.value).toBe("DEMO");
  expect(status.textContent).toBe("Searching…");
  expect(status.hasAttribute("data-show")).toBe(false);
  expect(button.querySelector(".fa-spinner.fa-spin")).not.toBeNull();
  expect(button.querySelector(".fa-search")).toBeNull();
  expect(button.getAttribute("aria-busy")).toBe("true");

  await Promise.resolve();
  expect(input.value).toBe("2:4990-6010");
  expect(document.activeElement).toBe(viewer);
  expect(status.textContent).toBe("Match for “DEMO”");
  expect(status.hasAttribute("data-show")).toBe(true);
  expect(button.querySelector(".fa-search")).not.toBeNull();
  expect(button.getAttribute("aria-busy")).toBe("false");
  jest.advanceTimersByTime(SEARCH_TOOLTIP_DURATION_MS.match - 1);
  expect(status.hasAttribute("data-show")).toBe(true);
  jest.advanceTimersByTime(1);
  expect(status.hasAttribute("data-show")).toBe(false);
});

test("a match on an unsupported chromosome keeps the current view and query", async () => {
  const { search, input, button, status, pos } = setup();
  const originalRegion = pos.getRegion();
  search.mockResolvedValue({ ...match, chromosome: "MT" });
  input.value = "DEMO";
  button.click();
  await Promise.resolve();

  expect(pos.getRegion()).toEqual(originalRegion);
  expect(input.value).toBe("DEMO");
  expect(document.activeElement).toBe(input);
  expect(button.getAttribute("aria-busy")).toBe("false");
  expect(status.hasAttribute("data-show")).toBe(true);
  expect(status.textContent).toBe("Chromosome MT is not supported.");
});

test.each([
  "MT:1-100",
  "1:100-",
  "1:100-200bp",
  "1:100-200-300",
  "1:0-100",
  "1:100-100",
  "1:200-100",
  "1:100-2001",
])("rejects %s without leaving the overview", (query) => {
  const { input, button, status, pos, session, search } = setup(true);
  const original = pos.getRegion();
  input.value = query;
  button.click();

  expect(pos.getRegion()).toEqual(original);
  expect(session.getChromViewActive()).toBe(true);
  expect(search).not.toHaveBeenCalled();
  expect(input.value).toBe(query);
  expect(document.activeElement).toBe(input);
  expect(status.getAttribute("data-kind")).toBe("notice");
  expect(status.hasAttribute("data-show")).toBe(true);
});

test("accepts the target chromosome's full range after an invalid search", () => {
  const { input, button, status, pos, session } = setup(true);
  input.value = "MT:1-100";
  button.click();
  expect(status.textContent).toBe("Chromosome MT is not supported.");

  input.value = "2:1-10000";
  button.click();
  expect(pos.getRegion()).toEqual({ chrom: "2", start: 1, end: 10000 });
  expect(session.getChromViewActive()).toBe(false);
  expect(status.textContent).toBe("");
});

test("a miss and a failed retry keep the query editable and the view unchanged", async () => {
  const { search, input, button, status, pos } = setup();
  search
    .mockResolvedValueOnce(null)
    .mockRejectedValueOnce(new Error("offline"));
  input.value = "unknown";
  button.click();
  await Promise.resolve();
  expect(status.textContent).toBe("Search did not find any matches");
  expect(document.activeElement).toBe(input);
  expect(status.hasAttribute("data-show")).toBe(true);
  expect(button.querySelector(".fa-search")).not.toBeNull();
  button.click();
  expect(status.hasAttribute("data-show")).toBe(false);
  await Promise.resolve();
  expect(status.textContent).toBe("Search failed. Try again.");
  expect(document.activeElement).toBe(input);
  expect(status.hasAttribute("data-show")).toBe(true);
  expect(button.getAttribute("aria-busy")).toBe("false");
  expect(input.value).toBe("unknown");
  expect(pos.getRegion()).toEqual({ chrom: "1", start: 1, end: 2000 });
  input.dispatchEvent(new Event("input"));
  expect(status.textContent).toBe("");
});

test("a missed search remains available on hover until dismissed", async () => {
  jest.useFakeTimers();
  const { search, input, button, status, viewer } = setup();
  search.mockResolvedValue(null);
  input.value = "unknown";
  button.click();
  await Promise.resolve();
  jest.advanceTimersByTime(SEARCH_TOOLTIP_DURATION_MS.match);
  expect(status.hasAttribute("data-show")).toBe(true);
  jest.advanceTimersByTime(
    SEARCH_TOOLTIP_DURATION_MS.notice - SEARCH_TOOLTIP_DURATION_MS.match,
  );
  expect(status.hasAttribute("data-show")).toBe(false);
  expect(status.textContent).toBe("Search did not find any matches");

  button.dispatchEvent(
    new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
  );
  expect(status.textContent).toBe("");
  expect(input.value).toBe("1:1-2000");
  expect(document.activeElement).toBe(viewer);
});

test("Escape cancels a pending search and returns to the viewer", async () => {
  const { controls, input, button, search, viewer, status } = setup();
  controls.focusSearch();
  const initial = input.value;
  input.value = "DEMO";
  search.mockResolvedValue(match);
  button.click();
  input.dispatchEvent(
    new KeyboardEvent("keydown", { key: "Escape", bubbles: true }),
  );
  await Promise.resolve();
  expect(document.activeElement).toBe(viewer);
  expect(input.value).toBe(initial);
  expect(status.textContent).toBe("");
});

test("a successful search from the overview opens the region for navigation", async () => {
  const { input, button, search, session, viewer } = setup(true);
  search.mockResolvedValueOnce(null).mockResolvedValueOnce(match);
  input.value = "typo";
  button.click();
  await Promise.resolve();
  expect(session.getChromViewActive()).toBe(true);
  expect(document.activeElement).toBe(input);
  input.value = "DEMO";
  button.click();
  await Promise.resolve();
  expect(session.getChromViewActive()).toBe(false);
  expect(document.activeElement).toBe(viewer);
});

test("a late match does not steal focus from another field", async () => {
  const { input, button, search } = setup();
  const other = document.createElement("input");
  document.body.appendChild(other);
  search.mockResolvedValue(match);
  input.value = "DEMO";
  button.click();
  other.focus();
  await Promise.resolve();
  expect(document.activeElement).toBe(other);
});

test("a late failure cannot replace a newer match", async () => {
  const { search, input, button, status } = setup();
  let reject: (error: Error) => void;
  search
    .mockReturnValueOnce(new Promise((_, fail) => (reject = fail)))
    .mockResolvedValueOnce(match);
  input.value = "slow";
  button.click();
  input.value = "DEMO";
  button.click();
  await Promise.resolve();
  reject(new Error("offline"));
  await Promise.resolve();
  expect(status.textContent).toBe("Match for “DEMO”");
});

test("late results cannot undo direct navigation or panning", async () => {
  const { controls, search, input, button, status, pos } = setup();
  search.mockResolvedValue(match);
  input.value = "slow";
  button.click();
  input.value = "1:100-200";
  button.click();
  expect(search).toHaveBeenCalledTimes(1);
  expect(input.value).toBe("1:100-200");
  expect(status.textContent).toBe("");
  await Promise.resolve();
  expect(pos.getXRange()).toEqual([100, 200]);

  input.value = "another";
  button.click();
  pos.setViewRange([300, 400]);
  controls.render({ positionOnly: true });
  await Promise.resolve();
  expect(input.value).toBe("1:300-400");
  expect(status.textContent).toBe("");
});
