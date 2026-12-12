/* Reading the structure of an AI analysis. */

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
    if (key && Object.hasOwn(SECTIONS, key)) sections.push({ key, title: SECTIONS[key], lines: [] });
    else if (sections.length) sections[sections.length - 1].lines.push(line);
    else preamble.push(line);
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
    .replace(/\\([[\]*_#])/g, "$1")
    .trim();
}

/* The complaint draft of a conversation's first analysis, with the user's edits. */
export const draftKey = (messageId) => `cg-letter-${messageId}`;

export function findDraft(messages) {
  const answer = messages.find((m) => m.role === "assistant");
  if (!answer) return null;
  const section = splitSections(answer.content).sections.find((s) => s.key === "complaint draft");
  if (!section?.body) return null;
  return { messageId: answer.id, original: plainDraft(section.body) };
}

export function parseSources(json) {
  try {
    const data = JSON.parse(json || "[]");
    return Array.isArray(data) ? data : [];
  } catch {
    return [];
  }
}
