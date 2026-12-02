import "../util/choice_select";
import type { ChoiceSelect } from "../util/choice_select";
import { SettingsMenu } from "./settings_menu";

test("can select the 25th annotation by browsing the picker", () => {
  const menu = new SettingsMenu();
  const picker =
    menu.shadowRoot.querySelector<ChoiceSelect>("#annotation-select");
  document.body.appendChild(picker);
  picker.setValues(
    Array.from({ length: 25 }, (_, i) => ({
      value: String(i + 1),
      label: `Track ${i + 1}`,
    })),
  );
  const last = picker.shadowRoot.querySelector(
    '[data-choice][data-value="25"]',
  );
  expect(last).not.toBeNull();
  last.dispatchEvent(new MouseEvent("mousedown", { bubbles: true }));
  expect(picker.getValues().map((choice) => choice.value)).toEqual(["25"]);
  picker.remove();
});
