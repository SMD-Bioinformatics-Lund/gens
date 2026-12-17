// Prefer using the raw constants
// Component specific info goes into the STYLE constant

export const HETEROZYGOUS_GENOTYPES = new Set(["0/1", "1/0", "0|1", "1|0"]);

export const ZINDICES = {
  trackMarkers: 1000,
  sideMenu: 2000,
};

export const ZOOM_STEPS = {
  A: 50 * 10 ** 6,
  B: 10 * 10 ** 6,
  C: 500 * 10 ** 3,
};

export const CHROMOSOME_START = 1;
export const FOCUS_SEARCH_KEY = "S";
export const SEARCH_PAD_FRAC = 0.02;
export const SEARCH_TOOLTIP_DURATION_MS = {
  match: 2000,
  notice: 3000,
};

// This is hard-coded for Scout at the moment. Will have to think about how to generalize
// when we get to that point
export const DEFAULT_VARIANT_THRES = 14;

export const COMBINED_SAMPLE_ID_DIVIDER = "___";

export const FONT_SIZE = {
  small: 10,
  medium: 12,
  large: 16,
};

export const FONT_WEIGHT = {
  header: 600,
  bold: 300,
};

export const ANIM_TIME = {
  medium: 150,
};

export const ICONS = {
  chromosomes: "fa-chart-bar",
  collapse: "fa-minimize",
  down: "fa-arrow-down",
  download: "fa-download",
  expand: "fa-maximize",
  help: "fa-circle-question",
  hide: "fa-eye-slash",
  info: "fa-table-cells",
  left: "fa-arrow-left",
  linkout: "fa-arrow-up-right-from-square",
  marker: "fa-marker",
  minus: "fa-minus",
  play: "fa-play",
  plus: "fa-plus",
  reset: "fa-rotate-right",
  right: "fa-arrow-right",
  search: "fa-search",
  settings: "fa-cog",
  spinner: "fa-spinner",
  refresh: "fa-arrows-rotate",
  show: "fa-eye",
  trash: "fa-trash",
  up: "fa-arrow-up",
  upload: "fa-upload",
  xmark: "fa-xmark",
  zoomin: "fa-search-plus",
  zoomout: "fa-search-minus",
};

export const NO_SAMPLE_TYPE_DEFAULT = "no-sample-type";

export const TRANSPARENCY = {
  s: "CC",
  m: "44",
  l: "22",
};

export const IDB_CACHE = {
  dbName: "gens-cache",
  transcriptsStore: "transcripts",
};

export const MANE_SELECT = "MANE Select";
export const MANE_PLUS_CLINICAL = "MANE Plus Clinical";

export const TRACK_IDS = {
  cov: "log2_cov",
  baf: "baf",
  variants: "variants",
  sample_annot: "sample_annot",
  genes: "genes",
  annot: "annot",
};

export const PROFILE_SETTINGS_VERSION = 3;

export const COLORS = {
  white: "#FFFFFF",
  black: "#222",
  green: "#71bd71",
  // darkGreen: "#315231",
  darkGray: "#555",
  lightGray: "#ccc",
  lighterGray: "#eee",
  extraLightGray: "#fafafa",
  yellow: "#dcd16f",
  red: "#f00",
  teal: "#008080",
  blue: "#4C6D94",
  orange: "#954000",
  purple: "#5E4B8B",
  gold: "#D4AF37",
  transparentYellow: "#dcd16f44",
  transparentBlue: "#55667722",
};

export const SIZES = {
  one: 1,
  xxs: 2,
  xs: 4,
  s: 6,
  m: 8,
  l: 12,
};

const font = "12px sans-serif";

export const TRACK_HEIGHTS = {
  xl: 200,
  l: 120,
  m: 45,
  s: 30,
  xs: 20,
  xxs: 10,
};

export const USED_TRACK_HEIGHTS = {
  trackView: {
    collapsedBand: TRACK_HEIGHTS.xs,
    collapsedDot: TRACK_HEIGHTS.m,
    expandedDot: TRACK_HEIGHTS.xl,
  },
};

// FIXME: Consider. Can we separate hom / het variants and their colors here?
const delColors = { hom: "rgb(102,0,0)", het: "rgb(204,0,0)" };
const dupColors = { hom: "rgb(0,0,102)", het: "rgb(0,0,153)" };
export const VARIANT_COLORS = {
  del: delColors,
  dup: dupColors,
  tdup: dupColors,
  default: { het: "rgb(102,102,102)", hom: "rgb(102,102,102)" },
};

// FIXME: First step is to gather all constants here
// FIXME: Then, the content below should be homogenized
export const STYLE = {
  regionSearch: {
    // Allow for a two-digit chromosome and two nine-digit positions, e.g. 10:100000000-110000000.
    expectedRegionChars: 22,
    fieldHeightPx: 20,
    tooltipMaxWidthCh: 32,
    tooltipLineHeight: 1.4,
    tooltipShadow: "0 2px 6px #0003",
    arrowSizePx: SIZES.m,
    arrowRightPx: 13,
    arrowRotationDeg: 45,
  },
  menu: {
    backgroundColor: COLORS.white,
    borderColor: COLORS.lightGray,
    textColor: COLORS.black,
    closeColor: COLORS.darkGray,
    borderWidth: 1,
    padding: SIZES.l,
    font,
    borderRadius: 6,
    margin: SIZES.s,
    headerSize: FONT_SIZE.large,
    headerFontWeight: FONT_WEIGHT.header,
    breadFontWeight: FONT_WEIGHT.bold,
    shadowSize: 2,
    transitionTime: "0.3s",
    width: 450,
    narrowWidth: 300,
  },
  bandTrack: {
    trackPadding: SIZES.l,
    bandPadding: SIZES.xxs,
    edgeColor: COLORS.darkGray,
    minBandWidth: 2,
    dynamicPadThreshold: 40,
    dynamicPadFraction: 8,
    trackViewHeight: TRACK_HEIGHTS.s,
    arrowSpacing: 30,
    arrowHeightFraction: 0.3,
    arrowLength: 3,
    arrowLineWidth: 2,
  },
  dotTrack: {
    dotSize: 2,
    dotColor: COLORS.black,
  },
  ideogramMarker: {
    leftMargin: SIZES.xs,
    borderWidth: 2,
  },
  bands: {
    edgeColor: COLORS.darkGray,
    edgeWidth: 1,
  },
  overviewTrack: {
    titleSpace: 20,
    labelPad: SIZES.s,
  },
  tracks: {
    // edgeColor: colors.white,
    edgeColor: COLORS.extraLightGray,
    gridColor: COLORS.extraLightGray,
    textFrameColor: COLORS.lightGray,
    dashLength: 4,
    dashGap: 8,
    gridLineWidth: 1,
    // nts per pixel
    zoomLevel: {
      showDetails: 5000,
    },
    font,
    textColor: COLORS.darkGray,
    textPadding: SIZES.xs,
    textFramePadding: SIZES.xxs,
    textLaneSize: 20,
    backgroundColor: COLORS.white,
    frameLineWidth: 2,
    trackHeight: TRACK_HEIGHTS,
    backgroundColorTransparency: 0.1,
  },
  positionTrack: {
    sizePadFraction: 0.02,
    tickCount: 12,
    tickHeight: 4,
  },
  ideogramTrack: {
    endBevelProportion: 0.05,
    centromereIndentProportion: 0.3,
    xPad: SIZES.m,
    yPad: SIZES.xs,
    lineColor: COLORS.darkGray,
    lineWidth: 1,
    stainToColor: {
      acen: "#673888",
      gneg: "#FFFAF0",
      gvar: "#4C6D94",
      gpos25: "#333",
      gpos50: "#777",
      gpos75: "#AAA",
      gpos100: "#EEE",
    },
  },
  yAxis: {
    width: 40,
    textPad: SIZES.s,
    backgroundColor: COLORS.extraLightGray,
  },
  colors: COLORS,
};

export const CHROMOSOMES: Chromosome[] = [
  "1",
  "2",
  "3",
  "4",
  "5",
  "6",
  "7",
  "8",
  "9",
  "10",
  "11",
  "12",
  "13",
  "14",
  "15",
  "16",
  "17",
  "18",
  "19",
  "20",
  "21",
  "22",
  "X",
  "Y",
];

export const bandTrackTypes: TrackType[] = [
  "annotation",
  "gene",
  "gene-list",
  "sample-annotation",
  "variant",
];
export const dotTrackTypes: TrackType[] = ["dot-baf", "dot-cov"];

export const BAF_Y_RANGE: [number, number] = [0, 1];
export const DEFAULT_COV_Y_RANGE: [number, number] = [-3, 3];
