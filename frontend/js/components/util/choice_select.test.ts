import { ChoiceSelect } from "./choice_select";

test.each([true, false])(
  "refreshes labels with selected option %s",
  (selected) => {
    const picker = new ChoiceSelect();
    document.body.appendChild(picker);
    picker.setValues([
      { value: "first", label: "First" },
      { value: "second", label: "Old label", selected },
    ]);
    const select = picker.shadowRoot.querySelector("select");
    const [first, second] = select.options;

    picker.updateLabels([{ value: "second", label: "New label" }]);

    expect(select.options[0]).toBe(first);
    expect(select.options[1]).toBe(second);
    expect(first.label).toBe("First");
    expect(second.label).toBe("New label");
    if (selected) {
      expect(picker.getValue()).toMatchObject({
        value: "second",
        label: "New label",
      });
    } else {
      expect(picker.getValue()).toBeNull();
    }
    picker.remove();
  },
);
