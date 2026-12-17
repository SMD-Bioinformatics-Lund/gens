import { InputControls } from "./components/input_controls";
import { SideMenu } from "./components/side_menu/side_menu";
import { FOCUS_SEARCH_KEY } from "./constants";
import { setupDragging } from "./movements/dragging";
import { setupShortcuts } from "./shortcuts";
import { GensSession } from "./state/gens_session";

const controls = new InputControls();
const sideMenu = document.createElement("side-menu") as SideMenu;

beforeAll(() => {
  document.body.append(controls, sideMenu);
  setupShortcuts({} as GensSession, sideMenu, controls, jest.fn(), jest.fn());
});

afterEach(() => {
  controls.querySelector("input").blur();
  sideMenu.removeAttribute("drawer-open");
});

function pressSearchKey(options: KeyboardEventInit = {}) {
  const event = new KeyboardEvent("keydown", {
    key: FOCUS_SEARCH_KEY.toLowerCase(),
    bubbles: true,
    cancelable: true,
    ...options,
  });
  document.activeElement.dispatchEvent(event);
  return event;
}

test("the search shortcut selects the entire field without intercepting typing", () => {
  const input = controls.querySelector("input");
  input.value = "1:100-200";
  expect(pressSearchKey().defaultPrevented).toBe(true);
  expect(document.activeElement).toBe(input);
  expect(input.selectionStart).toBe(0);
  expect(input.selectionEnd).toBe(input.value.length);
  input.setSelectionRange(1, 1);
  expect(pressSearchKey().defaultPrevented).toBe(false);
  expect(input.selectionStart).toBe(1);
});

test.each(["ctrlKey", "metaKey", "altKey", "shiftKey", "isComposing"])(
  "leaves the search key alone with %s",
  (flag) => {
    expect(pressSearchKey({ [flag]: true }).defaultPrevented).toBe(false);
    expect(document.activeElement).toBe(document.body);
  },
);

test("leaves focus in other editors and ignores the shortcut in settings", () => {
  const editor = document.createElement("textarea");
  document.body.appendChild(editor);
  editor.focus();
  expect(pressSearchKey().defaultPrevented).toBe(false);
  expect(document.activeElement).toBe(editor);
  editor.remove();

  sideMenu.setAttribute("drawer-open", "");
  expect(pressSearchKey().defaultPrevented).toBe(false);
  expect(document.activeElement).toBe(document.body);
});

test("Space types in search and still enables dragging in the viewer", () => {
  const tracks = document.createElement("div");
  setupDragging(tracks, jest.fn());
  const space = { key: " ", code: "Space", bubbles: true, cancelable: true };
  controls.focusSearch();
  const typed = new KeyboardEvent("keydown", space);
  document.activeElement.dispatchEvent(typed);
  expect(typed.defaultPrevented).toBe(false);
  expect(tracks.classList.contains("grabbable")).toBe(false);

  controls.querySelector("input").blur();
  document.dispatchEvent(new KeyboardEvent("keydown", space));
  expect(tracks.classList.contains("grabbable")).toBe(true);
  document.dispatchEvent(new KeyboardEvent("keyup", space));
});
