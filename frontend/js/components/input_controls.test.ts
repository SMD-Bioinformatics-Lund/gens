import { GensSession } from "../state/gens_session";
import { SessionPosition } from "../state/session_helpers/session_position";
import { InputControls } from "./input_controls";

const match = { chromosome: "2", start: 5000, end: 6000 };

function setup() {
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
    getChromViewActive: () => false,
  } as GensSession;
  const controls = new InputControls();
  document.body.appendChild(controls);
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
    (settings) => controls.render(settings),
    false,
  );
  controls.render({});
  const input = controls.querySelector("input");
  const button = controls.querySelector<HTMLButtonElement>("#search");
  const status = controls.querySelector('[role="status"]');
  return { controls, pos, search, input, button, status };
}

afterEach(() => {
  document.body.replaceChildren();
  jest.useRealTimers();
});

test("Enter shows progress and briefly links the query to the new coordinates", async () => {
  jest.useFakeTimers();
  const { controls, search, input, button, status } = setup();
  search.mockResolvedValue(match);
  input.value = "DEMO";
  input.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter" }));
  controls.render({ resized: true });
  expect(input.value).toBe("DEMO");
  expect(status.textContent).toBe("Searching…");
  expect(button.getAttribute("aria-busy")).toBe("true");

  await Promise.resolve();
  expect(input.value).toBe("2:4990-6010");
  expect(status.textContent).toBe("Match for “DEMO”");
  expect(button.getAttribute("aria-busy")).toBe("false");
  jest.advanceTimersByTime(3000);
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
  expect(status.textContent).toBe("No match found.");
  button.click();
  await Promise.resolve();
  expect(status.textContent).toBe("Search failed. Try again.");
  expect(button.getAttribute("aria-busy")).toBe("false");
  expect(input.value).toBe("unknown");
  expect(pos.getRegion()).toEqual({ chrom: "1", start: 1, end: 2000 });
  input.dispatchEvent(new Event("input"));
  expect(status.textContent).toBe("");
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
