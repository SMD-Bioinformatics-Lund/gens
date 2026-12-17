import {
  ANIM_TIME,
  CHROMOSOME_START,
  CHROMOSOMES,
  COLORS,
  FOCUS_SEARCH_KEY,
  ICONS,
  SEARCH_PAD_FRAC,
  SEARCH_TOOLTIP_DURATION_MS,
  SIZES,
  STYLE,
} from "../constants";
import { GensSession } from "../state/gens_session";
import { getPan, parseRegionDesignation } from "../util/navigation";
import { clampRange, rangeSize } from "../util/utils";

const style = STYLE.regionSearch;
const template = document.createElement("template");
template.innerHTML = String.raw`
  <style>
    /* Make the light-dom component expand horizontally */
    input-controls {
      flex: 1;
    }
    #input-controls-container {
      display: flex;
      flex: 1;
      flex-direction: row;
      justify-content: space-between;
    }
    #input-controls-center, #input-controls-right, #region-search {
      display: flex;
      align-items: center;
      gap: ${SIZES.m}px;
    }
    #region-search {
      position: relative;
    }
    #region-field {
      width: ${style.expectedRegionChars}ch;
      height: ${style.fieldHeightPx}px;
    }
    #search-status {
      display: block;
      position: absolute;
      top: calc(100% + ${SIZES.l}px);
      right: 0;
      width: max-content;
      max-width: ${style.tooltipMaxWidthCh}ch;
      overflow-wrap: anywhere;
      font-weight: normal;
      line-height: ${style.tooltipLineHeight};
      box-shadow: ${style.tooltipShadow};
      pointer-events: none;
      opacity: 0;
    }
    #search-status::before {
      content: "";
      position: absolute;
      right: ${style.arrowRightPx}px;
      top: -${style.arrowSizePx / 2}px;
      width: ${style.arrowSizePx}px;
      height: ${style.arrowSizePx}px;
      background: inherit;
      transform: rotate(${style.arrowRotationDeg}deg);
    }
    #search-status[data-show],
    #region-search:hover #search-status[data-kind="notice"]:not(:empty) {
      opacity: 1;
    }
    @media (prefers-reduced-motion: no-preference) {
      #search-status[data-kind="match"]:not([data-show]) {
        transition: opacity ${ANIM_TIME.medium}ms ease-out;
      }
    }
    #logo-part {
      display: flex;
      flex-direction: row;
    }
    #info-button {
      position: relative;
    }
    #info-warning-badge {
      position: absolute;
      top: ${SIZES.xxs}px;
      right: ${SIZES.xxs}px;
      width: ${SIZES.m}px;
      height: ${SIZES.m}px;
      border-radius: 50%;
      background: ${COLORS.red};
      display: none;
    }
    #info-warning-badge.visible {
      display: inline-block;
    }
  </style>
  <div id="input-controls-container">
    <div id="logo-part">
      <a id="gens-home-link" href="">
        <div id="logo-container">
          <span class='logo'></span>
        </div>
      </a>
      <header-info id="header-info" style="padding-left: ${SIZES.xs}px"></header-info>
    </div>

    <div id="input-controls-center">
      <button title="Pan left" id="pan-left" class='button pan'>
        <span class="fas ${ICONS.left}"></span>
      </button>
      <button title="Zoom in" id="zoom-in" class='button zoom'>
        <span class="fas ${ICONS.zoomin}"></span>
      </button>
      <button title="Zoom out" id="zoom-out" class='button zoom'>
        <span class="fas ${ICONS.zoomout}"></span>
      </button>
      <button title="Pan right" id="pan-right" class='button pan'>
        <span class="fas ${ICONS.right}"></span>
      </button>
      <button title="Reset zoom" id="zoom-reset" class='button zoom'>
        <span class="fas ${ICONS.reset}"></span>
      </button>
      <div id="region-search">
        <input id="region-field" type="text" class="text-input"
          title="Focus search (${FOCUS_SEARCH_KEY})" aria-keyshortcuts="${FOCUS_SEARCH_KEY}"
          aria-label="Region, gene or annotation" aria-describedby="search-status">
        <button aria-label="Run search" aria-describedby="search-status" id="search" class='button pan'>
          <span class="fas ${ICONS.search}" aria-hidden="true"></span>
        </button>
        <span id="search-status" class="tooltip" role="status"></span>
      </div>
      <button title="Toggle marker mode" id="toggle-marker" class='button pan'>
        <span class="fas ${ICONS.marker}"></span>
      </button>
    </div>

    <div id="input-controls-right">
      <button title="Toggle chromosome view" id="chromosome-view-button" class='button'>
        <span class="fas ${ICONS.chromosomes}"></span>
      </button>
      <button title="Open info menu" id="info-button" class="button">
        <span id="info-warning-badge"></span>
        <span class="fas ${ICONS.info}"></span>
      </button>
      <button title="Open help menu" id="help-button" class="button">
        <span class="fas ${ICONS.help}"></span>
      </button>
      <button title="Open settings menu" id="settings-button" class='button'>
        <span class="fas ${ICONS.settings}"></span>
      </button>
    </div>
  </div>
`;

export class InputControls extends HTMLElement {
  private panLeftButton: HTMLButtonElement;
  private panRightButton: HTMLButtonElement;
  private zoomInButton: HTMLButtonElement;
  private zoomOutButton: HTMLButtonElement;
  private zoomResetButton: HTMLButtonElement;
  private regionField: HTMLInputElement;
  private toggleMarkerButton: HTMLButtonElement;
  private chromosomeViewButton: HTMLButtonElement;
  private infoButton: HTMLButtonElement;
  private helpButton: HTMLButtonElement;
  private settingsButton: HTMLButtonElement;

  private searchButton: HTMLButtonElement;
  private searchStatus: HTMLSpanElement;
  private searchId = 0;
  private statusTimer: number;
  private displayedRegion: string;
  private infoWarningBadge: HTMLSpanElement;

  private gensHomeLink: HTMLAnchorElement;

  private onPositionChange: (newXRange: [number, number]) => void;
  private getMarkerOn: () => boolean;
  private onToggleMarker: () => void;
  private onOpenSettings: () => void;
  private onOpenInfo: () => void;
  private onOpenHelp: () => void;
  private onToggleChromView: () => void;
  private onSearch: (query: string) => Promise<ApiSearchResult | null>;
  private onFocusViewer: () => void;
  private onChange: (settings: RenderSettings) => void;

  private session: GensSession;

  initialize(
    session: GensSession,
    onPositionChange: (newXRange: [number, number]) => void,
    onOpenSettings: () => void,
    onOpenInfo: () => void,
    onOpenHelp: () => void,
    onToggleChromView: () => void,
    onSearch: (query: string) => Promise<ApiSearchResult | null>,
    onFocusViewer: () => void,
    onChange: (settings: RenderSettings) => void,
    hasInfoWarning: boolean,
  ) {
    this.session = session;
    this.onOpenSettings = onOpenSettings;
    this.onOpenInfo = onOpenInfo;
    this.onOpenHelp = onOpenHelp;
    this.onToggleChromView = onToggleChromView;
    this.getMarkerOn = () => this.session.getMarkerModeOn();
    this.onToggleMarker = () => this.session.toggleMarkerMode();
    this.onPositionChange = onPositionChange;
    this.onSearch = onSearch;
    this.onFocusViewer = onFocusViewer;
    this.onChange = onChange;

    this.panLeftButton.onclick = () => {
      this.panLeft();
    };

    this.panRightButton.onclick = () => {
      this.panRight();
    };

    this.zoomInButton.onclick = () => {
      this.session.pos.zoomIn();
      this.onChange({ positionOnly: true, reloadData: true });
    };

    this.zoomOutButton.onclick = () => {
      this.session.pos.zoomOut();
      this.onChange({ positionOnly: true, reloadData: true });
    };

    this.zoomResetButton.onclick = () => {
      this.resetZoom();
    };

    this.toggleMarkerButton.onclick = () => this.session.toggleMarkerMode();

    this.gensHomeLink.href = session.getGensBaseURL();

    if (hasInfoWarning) {
      this.infoWarningBadge.classList.add("visible");
    } else {
      this.infoWarningBadge.classList.remove("visible");
    }
  }

  connectedCallback() {
    this.appendChild(template.content.cloneNode(true));

    this.panLeftButton = this.querySelector("#pan-left");
    this.panRightButton = this.querySelector("#pan-right");
    this.zoomInButton = this.querySelector("#zoom-in");
    this.zoomOutButton = this.querySelector("#zoom-out");
    this.zoomResetButton = this.querySelector("#zoom-reset");
    this.regionField = this.querySelector("#region-field");
    this.toggleMarkerButton = this.querySelector("#toggle-marker");
    this.gensHomeLink = this.querySelector("#gens-home-link");

    this.chromosomeViewButton = this.querySelector("#chromosome-view-button");
    this.infoButton = this.querySelector("#info-button");
    this.helpButton = this.querySelector("#help-button");
    this.settingsButton = this.querySelector("#settings-button");

    this.infoWarningBadge = this.querySelector("#info-warning-badge");

    this.searchButton = this.querySelector("#search");
    this.searchStatus = this.querySelector("#search-status");

    this.chromosomeViewButton.addEventListener("click", () => {
      this.onToggleChromView();
    });

    this.settingsButton.addEventListener("click", () => {
      this.onOpenSettings();
    });

    this.infoButton.addEventListener("click", () => {
      this.onOpenInfo();
    });

    this.helpButton.addEventListener("click", () => {
      this.onOpenHelp();
    });

    this.searchButton.addEventListener("click", () => this.search());
    this.regionField.addEventListener("focus", () => this.regionField.select());
    this.regionField.addEventListener("input", () => this.resetSearch());
    this.querySelector("#region-search").addEventListener(
      "keydown",
      (e: KeyboardEvent) => {
        if (e.isComposing) return;
        if (e.key === "Escape") {
          e.preventDefault();
          e.stopPropagation();
          this.resetSearch();
          this.regionField.value = this.displayedRegion;
          this.onFocusViewer();
        } else if (e.key === "Enter" && e.target === this.regionField) {
          e.preventDefault();
          this.searchButton.click();
        }
      },
    );
  }

  focusSearch() {
    this.regionField.focus();
  }

  private setSearchStatus(
    message: string,
    kind: "searching" | "match" | "notice" = "notice",
  ) {
    window.clearTimeout(this.statusTimer);
    const busy = kind === "searching";
    this.searchStatus.dataset.kind = kind;
    this.searchStatus.textContent = message;
    this.searchButton.title = message ? "" : "Run search";
    this.searchButton.setAttribute("aria-busy", String(busy));
    this.searchButton.querySelector("span").className = busy
      ? `fas ${ICONS.spinner} fa-spin`
      : `fas ${ICONS.search}`;

    const show = !!message && !busy;
    this.searchStatus.toggleAttribute("data-show", show);
    if (show) {
      this.statusTimer = window.setTimeout(
        () => this.searchStatus.removeAttribute("data-show"),
        SEARCH_TOOLTIP_DURATION_MS[kind],
      );
    }
  }

  private resetSearch() {
    this.searchId++;
    this.setSearchStatus("");
  }

  private getSearchChromSize(chrom: string): number | null {
    const size = this.session.pos.getChromSize(chrom);
    if (!Number.isSafeInteger(size) || size < CHROMOSOME_START) {
      this.setSearchStatus(`Chromosome ${chrom} is not supported.`);
      return null;
    }
    return size;
  }

  private async search() {
    this.focusSearch();
    this.resetSearch();
    const query = this.regionField.value.trim();
    if (!query) {
      this.setSearchStatus("Enter a search term.");
      return;
    }
    if (query.includes(":")) {
      const region = parseRegionDesignation(query);
      if (!region) {
        this.setSearchStatus(
          "Use chromosome:start-end, for example 1:100-200.",
        );
        return;
      }
      const { chrom, start, end } = region;
      const size = this.getSearchChromSize(chrom);
      if (size === null) return;
      if (start < CHROMOSOME_START || start >= end || end > size) {
        this.setSearchStatus(
          `Enter an increasing range from ${CHROMOSOME_START} to ${size}.`,
        );
        return;
      }
      this.goToRegion(chrom as Chromosome, [start, end]);
      return;
    }
    if (CHROMOSOMES.includes(query as Chromosome)) {
      if (this.getSearchChromSize(query) === null) return;
      this.goToRegion(query as Chromosome);
      return;
    }

    const id = this.searchId;
    this.setSearchStatus("Searching…", "searching");
    let result: ApiSearchResult | null;
    try {
      result = await this.onSearch(query);
    } catch {
      if (id === this.searchId) {
        this.setSearchStatus("Search failed. Try again.");
      }
      return;
    }
    if (id !== this.searchId) return;
    if (result == null) {
      this.setSearchStatus("Search did not find any matches");
      return;
    }

    const chrom = result.chromosome;
    const chromSize = this.getSearchChromSize(chrom);
    if (chromSize === null) return;

    const range = extendRange([result.start, result.end]);
    this.goToRegion(
      chrom as Chromosome,
      clampRange(range, CHROMOSOME_START, chromSize),
    );
    this.setSearchStatus(`Match for “${query}”`, "match");
  }

  private goToRegion(chrom: Chromosome, range?: Rng) {
    const chromosomeChange = chrom !== this.session.pos.getChromosome();
    this.session.pos.setChromosome(chrom, range);
    if (this.session.getChromViewActive()) this.session.toggleChromViewActive();
    // Replace the query with coordinates even when it matches the current view.
    this.displayedRegion = "";
    this.onChange({ reloadData: true, positionOnly: true, chromosomeChange });
    if (document.activeElement === this.regionField) this.onFocusViewer();
  }

  render(_settings: RenderSettings) {
    this.toggleMarkerButton.style.backgroundColor = this.getMarkerOn()
      ? COLORS.lightGray
      : "";

    const region = this.session.pos.getRegion();
    const coordinates = `${region.chrom}:${region.start}-${region.end}`;
    if (coordinates !== this.displayedRegion) {
      this.resetSearch();
      this.displayedRegion = coordinates;
      this.regionField.value = coordinates;
    }

    this.chromosomeViewButton.style.backgroundColor =
      this.session.getChromViewActive() ? COLORS.lightGray : "";
  }

  panLeft() {
    const currRange = this.session.pos.getXRange();
    const newXRange = getPan(currRange, "left", CHROMOSOME_START);
    this.onPositionChange(newXRange);
  }

  panRight() {
    const currXRange = this.session.pos.getXRange();
    const newXRange = getPan(
      currXRange,
      "right",
      this.session.pos.getCurrentChromSize(),
    );
    this.onPositionChange(newXRange);
  }

  resetZoom() {
    const xRange = [
      CHROMOSOME_START,
      this.session.pos.getCurrentChromSize(),
    ] as Rng;
    this.onPositionChange(xRange);
  }

  toggleMarkerMode() {
    this.onToggleMarker();
  }
}

function extendRange(startRange: Rng): Rng {
  const range = rangeSize(startRange);
  const fracDiff = range * SEARCH_PAD_FRAC;
  const usedStart = Math.ceil(startRange[0] - fracDiff / 2);
  const usedEnd = Math.floor(startRange[1] + fracDiff / 2);
  return [usedStart, usedEnd];
}

customElements.define("input-controls", InputControls);
