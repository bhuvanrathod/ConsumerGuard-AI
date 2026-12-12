/* Landing page. */

import { h, DISCLAIMER } from "../ui.js";

const FEATURES = [
  ["Structured complaint analysis",
    "Complaint category, a summary, the rights and legal provisions that may apply, possible violations and recommended actions.",
    "/assistant", "Open the assistant"],
  ["Sources you can check",
    "Each answer lists the passages retrieved for it, with the document name and, where available, the page and section.",
    "/sources", "Browse legal sources"],
  ["Follow-up questions and history",
    "Ask about refunds, replacements or documents to keep. Conversations are saved to your account.",
    "/assistant", "Continue a conversation"],
  ["A complaint draft to download",
    "Edit the draft letter, then download it as a Word, PDF or text file.",
    "/guidance", "Read the filing guidance"],
];

const STEPS = [
  ["Describe the problem", "Say what you bought, when, how much you paid and how the business responded."],
  ["Review the analysis", "Read the explanation and open the legal passages behind it."],
  ["Take action", "Collect your evidence, adapt the draft and follow the filing guidance."],
];

export function home(view, { user }) {
  const start = user ? "/assistant" : "/signup";
  view.append(
    h("section", { class: "hero" },
      h("div", { class: "container" },
        h("p", { class: "eyebrow" }, "Consumer protection assistance for India"),
        h("h1", null, "Understand your consumer rights before you file a complaint"),
        h("p", { class: "lead" },
          "Describe a dispute in plain language. ConsumerGuard AI searches Indian consumer " +
          "protection documents, explains your options and shows what it relied on."),
        h("div", { class: "actions" },
          h("a", { class: "btn btn-primary btn-large", href: start }, user ? "Start a complaint" : "Create a free account"),
          h("a", { class: "btn btn-large", href: "/sources" }, "View legal sources")))),

    h("section", { class: "section" },
      h("div", { class: "container" },
        h("h2", null, "What you can do"),
        h("div", { class: "columns two" }, FEATURES.map(([title, text, href, link]) =>
          h("article", { class: "feature" },
            h("h3", null, title), h("p", null, text), h("a", { href }, link)))))),

    h("section", { class: "section section-tint" },
      h("div", { class: "container" },
        h("h2", null, "How it works"),
        h("ol", { class: "columns three steps" }, STEPS.map(([title, text]) =>
          h("li", null, h("h3", null, title), h("p", null, text)))))),

    h("section", { class: "section" },
      h("div", { class: "container help-band" },
        h("div", null,
          h("h2", null, "Need help now?"),
          h("p", null, "The National Consumer Helpline takes up grievances before any formal case. Call 1915.")),
        h("a", { class: "btn", href: "https://consumerhelpline.gov.in", target: "_blank", rel: "noopener noreferrer" },
          "Visit the helpline website")),
      h("div", { class: "container" }, h("p", { class: "fine" }, DISCLAIMER))),
  );
}
