import { STYLE } from "../../constants";
import { InfoField } from "./menu_content_utils";

const style = STYLE.menu;

export function getAHref(label: string, href: string): HTMLAnchorElement {
  const a = document.createElement("a");
  a.textContent = label;
  a.href = href;
  a.target = "_blank";
  a.rel = "noopener";
  return a;
}

export function getSimpleButton(
  text: string,
  onClick: () => void,
): HTMLDivElement {
  const button = document.createElement("div") as HTMLDivElement;

  button.innerHTML = text;
  button.style.cursor = "pointer";
  button.style.border = "1px solid #ccc";
  button.onclick = onClick;
  button.style.padding = "4px 8px";
  button.style.borderRadius = "4px";
  button.style.display = "inline-block";
  button.style.width = "auto";
  return button;
}

export function getIconButton(
  icon: string,
  title: string,
  onClick: () => void,
): HTMLDivElement {
  const button = getSimpleButton("", onClick);
  button.title = title;
  button.className = "icon-button";

  const iconElem = document.createElement("span") as HTMLSpanElement;
  iconElem.classList = `fas ${icon} fa-fw`;
  button.appendChild(iconElem);

  return button;
}

export function getURLRow(text: string) {
  const row = getContainer("row");
  const span = document.createElement("span");

  const pmid = "(PMID:\\s*(\\d+))";
  const url = "(https?:\\/\\/[^\\s)]+)";
  const www = "(www\\.[^\\s)]+)";
  const omim = "(OMIM #(\\d+))";
  const orpha = "(ORPHA:\\s*(\\d+))";
  const vcv = "(VCV\\d+(?:\\.\\d+)?)";
  const rcv = "(RCV\\d+(?:\\.\\d+)?)";

  const combined_regex = new RegExp(
    [pmid, url, www, omim, orpha, vcv, rcv].join("|"),
    "g",
  );

  const groups = {
    pmid: 1,
    pmidId: 2,
    http: 3,
    www: 4,
    omim: 5,
    omimId: 6,
    orpha: 7,
    orphaId: 8,
    vcv: 9,
    rcv: 10,
  };

  let lastIndex = 0;
  let match: RegExpExecArray | null;
  while ((match = combined_regex.exec(text)) != null) {
    if (match.index > lastIndex) {
      span.appendChild(
        document.createTextNode(text.slice(lastIndex, match.index)),
      );
    }

    const pmid_match = match[groups.pmid];
    let url: string;
    let label: string;
    let prefix: string | null = null;
    if (pmid_match) {
      const pmid = match[groups.pmidId];
      prefix = "PMID: ";
      label = pmid;
      url = `https://pubmed.ncbi.nlm.nih.gov/${pmid}`;
    } else if (match[groups.http] || match[groups.www]) {
      url = match[groups.http] || match[groups.www];

      label = url;
      if (match[groups.www]) {
        url = "http://" + url;
      }
    } else if (match[groups.omim]) {
      const omimId = match[groups.omimId];
      prefix = "OMIM #";
      label = omimId;
      url = `https://omim.org/entry/${omimId}`;
    } else if (match[groups.orpha]) {
      const orphaId = match[groups.orphaId];
      prefix = "ORPHA: ";
      label = orphaId;
      url = `https://www.orpha.net/en/disease/detail/${orphaId}`;
    } else if (match[groups.vcv]) {
      const vcvId = match[groups.vcv];
      label = vcvId;
      url = `https://www.ncbi.nlm.nih.gov/clinvar/variation/${vcvId}/`;
    } else if (match[groups.rcv]) {
      const rcvId = match[groups.rcv];
      label = rcvId;
      url = `https://www.ncbi.nlm.nih.gov/clinvar/${rcvId}`;
    }
    if (prefix != null) {
      const prefixSpan = document.createTextNode(prefix);
      span.appendChild(prefixSpan);
    }
    const aHref = getAHref(label, url);
    span.appendChild(aHref);

    lastIndex = combined_regex.lastIndex;
  }

  if (lastIndex < text.length) {
    span.appendChild(document.createTextNode(text.slice(lastIndex)));
  }

  row.appendChild(span);

  return row;
}

export function getContainer(direction: "row" | "column", text?: string) {
  const row = document.createElement("div");
  row.className = `menu-${direction}`;
  row.style.display = "flex";
  row.style.flexDirection = direction;
  row.style.flexWrap = "nowrap";
  if (text != null) {
    row.appendChild(getDiv(text));
  }
  return row;
}

export function getDiv(text?: string) {
  const div = document.createElement("div");
  if (text != null) {
    div.innerHTML = text;
  }
  return div;
}

export function makeRefDiv(
  name: string,
  pmid?: string,
  url?: string,
): HTMLDivElement {
  const row = getContainer("row");

  row.appendChild(getDiv(name));
  if (url != null) {
    row.appendChild(getDiv(",&nbsp;"));
    row.appendChild(getAHref("URL", url));
  }
  if (pmid != null) {
    row.appendChild(getDiv(`, PMID: ${pmid}`));
  }
  return row;
}

function labelDiv(text: string): HTMLDivElement {
  const label = document.createElement("div");
  label.classList.add("entry-key");
  label.textContent = text;
  label.style.fontWeight = `${style.headerFontWeight}`;
  label.style.color = `${style.textColor}`;
  return label;
}

export function getSection(
  header: string,
  entries: HTMLDivElement[],
): HTMLDivElement {
  const container = getContainer("column");

  const headerRow = getContainer("row");
  const headerDiv = labelDiv(header);
  headerRow.appendChild(headerDiv);
  container.appendChild(headerRow);

  if (entries.length > 0) {
    for (const entry of entries) {
      container.appendChild(entry);
    }
  } else {
    container.appendChild(getDiv("No comments"));
  }

  return container;
}

export function getEntry(infoEntry: InfoField): HTMLDivElement {
  const { key, url, value, color } = infoEntry;

  const row = getContainer("row");

  const label = labelDiv(key ?? "Info");

  let valueEl = document.createElement(url ? "a" : "div");
  valueEl.classList.add("menu-row-value");
  if (url) {
    valueEl = valueEl as HTMLAnchorElement;
    valueEl.href = url;
    valueEl.target = "_blank";
    valueEl.rel = "noopener noreferrer";
  }
  valueEl.textContent = value == null ? "N/A" : value.toString();
  if (color) {
    valueEl.style.color = color;
  }

  row.appendChild(label);
  row.appendChild(valueEl);
  return row;
}
