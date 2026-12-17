import { InputControls } from "./components/input_controls";
import { SideMenu } from "./components/side_menu/side_menu";
import { CHROMOSOMES, FOCUS_SEARCH_KEY } from "./constants";
import { GensSession } from "./state/gens_session";

export function isEditingField(): boolean {
  const active = document.activeElement as HTMLElement | null;
  return (
    !!active &&
    (active.isContentEditable ||
      active.matches("input, select, textarea, side-menu"))
  );
}

export function setupShortcuts(
  session: GensSession,
  sideMenu: SideMenu,
  inputControls: InputControls,
  onChromClick: (chrom: string) => void,
  onChange: (settings: RenderSettings) => void,
) {
  // Rebuild the keyboard shortcuts
  document.addEventListener("keydown", (e) => {
    if (e.defaultPrevented || e.isComposing) return;
    if (e.key === "Escape") {
      if (session.getMarkerModeOn()) {
        inputControls.toggleMarkerMode();
        return;
      }
      sideMenu.close();
      return;
    }

    if (isEditingField() || sideMenu.hasAttribute("drawer-open")) return;

    if (e.key === "ArrowLeft") {
      e.preventDefault();
      if (e.ctrlKey || e.metaKey) {
        const currChrom = session.pos.getChromosome();
        const currIndex = CHROMOSOMES.indexOf(currChrom);
        if (currIndex > 0) {
          const newChrom = CHROMOSOMES[currIndex - 1];
          onChromClick(newChrom);
        }
      } else {
        inputControls.panLeft();
      }
    }
    if (e.key === "ArrowRight") {
      e.preventDefault();
      if (e.ctrlKey || e.metaKey) {
        const currChrom = session.pos.getChromosome();
        const currIndex = CHROMOSOMES.indexOf(currChrom);
        if (currIndex < CHROMOSOMES.length - 1) {
          const newChrom = CHROMOSOMES[currIndex + 1];
          onChromClick(newChrom);
        }
      } else {
        inputControls.panRight();
      }
    }
    if (e.key === "ArrowUp") {
      e.preventDefault();
      session.pos.zoomIn();
      onChange({ positionOnly: true, reloadData: true });
    }
    if (e.key === "ArrowDown") {
      e.preventDefault();
      session.pos.zoomOut();
      onChange({ positionOnly: true, reloadData: true });
    }
    if (e.ctrlKey || e.metaKey || e.altKey || e.shiftKey) return;
    if (e.key.toUpperCase() === FOCUS_SEARCH_KEY) {
      e.preventDefault();
      inputControls.focusSearch();
    }
    if (e.key === "r") {
      inputControls.resetZoom();
    }
    if (e.key === "m") {
      inputControls.toggleMarkerMode();
    }
  });
}
