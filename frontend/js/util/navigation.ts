export function getPan(
  viewRange: [number, number],
  direction = "left",
  edge: number,
  speed = 0.1,
): [number, number] {
  const distance = Math.abs(Math.floor(speed * (viewRange[1] - viewRange[0])));
  let newStartX;
  let newEndX;
  if (direction === "left") {
    // Stop at the left edge
    newStartX = Math.max(edge, viewRange[0] - distance);
    newEndX = viewRange[1] - distance;
  } else {
    newStartX = viewRange[0] + distance;
    // Stop at the right edge
    newEndX = Math.min(viewRange[1] + distance, edge);
  }

  return [newStartX, newEndX];
}

export function parseRegionDesignation(query: string) {
  const match = /^([^:]+):(\d+)-(\d+)$/.exec(query);
  if (!match) return null;
  const [, chrom, start, end] = match;
  return { chrom, start: Number(start), end: Number(end) };
}

export function zoomIn(
  xCurrView: [number, number],
  zoomFactor: number = 0.2,
): [number, number] {
  const factor = Math.floor((xCurrView[1] - xCurrView[0]) * zoomFactor);
  const newStart = xCurrView[0] + factor;
  const newEnd = xCurrView[1] - factor;
  return [newStart, newEnd];
}

export function zoomOut(
  xCurrView: [number, number],
  maxX: number,
  zoomFactor: number = 3,
): [number, number] {
  const factor = Math.floor((xCurrView[1] - xCurrView[0]) / zoomFactor);
  let newStart = xCurrView[0] - factor < 1 ? 1 : xCurrView[0] - factor;
  let newEnd = xCurrView[1] + factor;

  newStart = Math.max(0, newStart);
  newEnd = Math.min(newEnd, maxX);

  return [newStart, newEnd];
}
