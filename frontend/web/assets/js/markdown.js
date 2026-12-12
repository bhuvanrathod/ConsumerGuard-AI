/* Formatting of AI answers. Raw HTML in an answer is shown as text, never run. */

import { h } from "./ui.js";

let parser = null;

function markdownParser() {
  if (!parser) {
    parser = window.markdownit({ html: false, linkify: false, breaks: false });
    parser.disable("image");
  }
  return parser;
}

export function markdown(text) {
  const element = h("div", { class: "prose" });
  // markdown-it escapes all HTML. Alignment styles are removed because the
  // site's security policy does not allow inline styles.
  element.innerHTML = markdownParser().render(text || "").replace(/ style="text-align:(left|right|center)"/g, "");
  for (const link of element.querySelectorAll("a")) {
    link.target = "_blank";
    link.rel = "noopener noreferrer nofollow";
  }
  return element;
}

export const SECTIONS = {
  "complaint category": "Complaint category",
  "summary of your situation": "Summary of your situation",
  "applicable consumer rights": "Applicable consumer rights",
  "relevant legal provisions": "Relevant legal provisions",
  "possible violations": "Possible violations",
  "recommended actions": "Recommended actions",
  "evidence checklist": "Evidence checklist",
  "where to file a complaint": "Where to file a complaint",
  "escalation path": "Where to file a complaint",
  "complaint draft": "Complaint draft",
  "important disclaimer": "Important disclaimer",
};

const HEADING = /^\s*#{1,4}\s*(?:\d+[.)]\s*)?\**(.+?)\**\s*:?\s*$/;

/* Split an analysis into { preamble, sections: [{ key, title, body }] }. */
export function splitSections(answer) {
  const preamble = [];
  const sections = [];
  for (const line of String(answer || "").split(/\r?\n/)) {
    const match = line.match(HEADING);
    const key = match && match[1].trim().toLowerCase();
    if (key && Object.hasOwn(SECTIONS, key)) {
      sections.push({ key, title: SECTIONS[key], lines: [] });
    } else if (sections.length) {
      sections[sections.length - 1].lines.push(line);
    } else {
      preamble.push(line);
    }
  }
  const tidy = (lines) => lines.join("\n").replace(/^-{3,}\s*$/gm, "").trim();
  return {
    preamble: tidy(preamble),
    sections: sections.map(({ key, title, lines }) => ({ key, title, body: tidy(lines) })),
  };
}

/* The draft letter as plain text: no code fences or Markdown emphasis. */
export function plainDraft(body) {
  return body
    .replace(/^```[a-z]*\s*$/gim, "")
    .replace(/\*\*(.+?)\*\*/g, "$1")
    .replace(/^#{1,6}\s*/gm, "")
    .replace(/\\([\[\]*_#])/g, "$1")
    .trim();
}
