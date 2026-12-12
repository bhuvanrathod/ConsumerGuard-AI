/* Legal sources, complaint guidance and about pages.

   Legal figures come from documents in data/raw/:
     - Consumer Protection Act, 2019: sections 2(9), 34(2), 35 and 69
     - Jurisdiction Rules, 2021: rules 3 to 5 (pecuniary limits)
     - Consumer Protection (E-Commerce) Rules, 2020: grievance officer timelines
   Update these pages if those documents change. */

import { api } from "../api.js";
import { h, replace, alert, loading, pageHeader, externalLink, DISCLAIMER } from "../ui.js";

const RIGHTS = [
  ["Safety", "To be protected against the marketing of goods, products or services that are hazardous to life and property."],
  ["Information", "To be informed about the quality, quantity, potency, purity, standard and price, to protect against unfair trade practices."],
  ["Choice", "To be assured, wherever possible, of access to a variety of goods, products or services at competitive prices."],
  ["Being heard", "To be heard, and to be assured that consumer interests receive due consideration at appropriate forums."],
  ["Redressal", "To seek redressal against unfair trade practices, restrictive trade practices or unscrupulous exploitation."],
  ["Awareness", "To consumer awareness."],
];

const EVIDENCE = [
  ["Defective product or warranty", "Invoice, warranty card, photos or video of the defect, job sheets from the service centre, and your written complaints."],
  ["Refund or return refused", "Order and payment proof, the return or refund policy as shown when you bought, pickup receipt, and replies from the seller."],
  ["Online purchase or suspected fraud", "Order page and seller details, screenshots of the listing, bank or UPI transaction reference, and all chats and emails. For payment fraud also report to your bank and the police cyber crime channel promptly."],
  ["Misleading advertisement", "A copy or recording of the advertisement, where and when you saw it, proof of purchase, and notes of what actually happened."],
  ["Delayed or missing delivery", "Order confirmation with the promised date, tracking history, payment proof and your follow-up messages."],
];

const section = (...children) => h("section", { class: "section" }, h("div", { class: "container" }, children));
const list = (tag, items) => h(tag, null, items.map((item) => h("li", null, item)));

function table(headings, rows) {
  return h("div", { class: "table-wrap" }, h("table", null,
    h("thead", null, h("tr", null, headings.map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", null, rows.map((row) => h("tr", null, row.map((cell) => h("td", null, cell)))))));
}

export function sources(view) {
  const results = h("div", null, loading("Loading the catalogue…"));
  const filter = h("input", {
    type: "search", id: "source-filter", placeholder: "Filter by title, authority or file name",
    oninput: () => draw(),
  });
  let documents = null;

  function draw() {
    if (!documents) return;
    const term = filter.value.trim().toLowerCase();
    const fields = ["document_title", "short_name", "issuing_authority", "filename", "gazette_reference"];
    const shown = documents.filter((d) => !term || fields.some((f) => String(d[f] || "").toLowerCase().includes(term)));
    replace(results,
      h("p", { class: "hint", role: "status" }, shown.length
        ? `${shown.length} document${shown.length === 1 ? "" : "s"}` : "No documents match that filter."),
      shown.map((d) => h("article", { class: "document" },
        h("h3", null, d.document_title || d.filename),
        h("p", { class: "meta" }, [d.issuing_authority, d.gazette_reference,
          d.effective_date && `Effective ${d.effective_date}`].filter(Boolean).join(" · ")),
        h("p", { class: "meta" }, h("span", { class: "badge" },
          d.source_type === "supplementary_txt" ? "Supplementary note"
            : d.source_type === "admin_upload" ? "Administrator upload" : "Official publication"),
          ` ${d.chunk_count} indexed passages · ${d.filename}`),
        !d.in_force && alert(`Not yet in force. The assistant will not cite it before ${d.effective_date}.`, "warning"),
        externalLink(d.source_page, "Official source page"))));
  }

  view.append(
    pageHeader("Reference", "Consumer rights and legal sources", "The assistant answers only from the documents listed on this page."),
    section(
      h("h2", null, "Your consumer rights"),
      h("p", { class: "hint" }, "Summarised from Section 2(9), Consumer Protection Act, 2019. Read the official text for exact wording."),
      table(["Right", "What it means"], RIGHTS)),
    h("section", { class: "section section-tint" }, h("div", { class: "container" },
      h("h2", null, "Document catalogue"),
      h("div", { class: "field" }, h("label", { for: "source-filter" }, "Filter documents"), filter),
      results)),
  );

  (async function load() {
    const result = await api.sources();
    if (!result.ok) {
      replace(results, alert(result.error),
        h("button", { type: "button", class: "btn", onclick: () => { replace(results, loading()); load(); } }, "Try again"));
      return;
    }
    documents = result.data;
    draw();
  })();
}

export function guidance(view, { user }) {
  view.append(
    pageHeader("Guidance", "How to take up a consumer complaint", "General steps for resolving a consumer dispute in India."),
    section(
      h("h2", null, "1. Raise it with the business"),
      list("ul", [
        "Write to the seller or service provider, state the facts and the remedy you want, and keep a copy.",
        "For online purchases, contact the platform's grievance officer. Under the E-Commerce Rules, 2020 the complaint is to be acknowledged within 48 hours and redressed within one month of receipt.",
      ]),
      h("h2", null, "2. Contact the National Consumer Helpline"),
      h("p", null, "Call 1915 or register at ",
        externalLink("https://consumerhelpline.gov.in", "consumerhelpline.gov.in"),
        ". The helpline takes up grievances with businesses before any formal case."),
      h("h2", null, "3. File before a Consumer Commission"),
      h("p", null, "The commission depends on the value of the goods or services paid as consideration (Jurisdiction Rules, 2021)."),
      table(["Consideration paid", "Commission"], [
        ["Up to ₹50 lakh", "District Commission"],
        ["Above ₹50 lakh, up to ₹2 crore", "State Commission"],
        ["Above ₹2 crore", "National Commission"],
      ]),
      h("p", { class: "hint" }, "The figures printed in the 2019 Act itself are different; the 2021 Rules revised them."),
      list("ul", [
        "A District Commission complaint may be filed where the opposite party resides or does business, where the cause of action arose, or where you reside or work (Section 34(2)).",
        "The Act allows electronic filing in the prescribed manner (Section 35).",
        "Complaints must ordinarily be filed within two years of the cause of action. A later complaint needs sufficient cause for the delay (Section 69).",
      ])),
    h("section", { class: "section section-tint" }, h("div", { class: "container" },
      h("h2", null, "Evidence to keep"),
      EVIDENCE.map(([title, text]) => h("details", null, h("summary", null, title), h("p", null, text))))),
    section(
      h("h2", null, "Writing the complaint"),
      list("ol", [
        "Your name, address and contact details, and those of the opposite party.",
        "What you bought or availed, the date and the amount paid.",
        "What went wrong, in date order.",
        "What you already did and the replies you received.",
        "The relief you are asking for.",
        "A numbered list of attached documents, then your signature and date.",
      ]),
      alert(`Procedures and fees change. Confirm current requirements with the commission or the National Consumer Helpline. ${DISCLAIMER}`, "info"),
      h("a", { class: "btn btn-primary", href: user ? "/assistant" : "/signup" }, "Get an analysis of your complaint")),
  );
}

export function about(view) {
  view.append(
    pageHeader("About", "About ConsumerGuard AI", "An assistant that helps people understand Indian consumer protection law and prepare a complaint."),
    section(
      h("h2", null, "How an answer is produced"),
      table(["Step", "What happens"], [
        ["Search", "Your description is converted into an embedding (all-MiniLM-L6-v2) and matched against passages stored in ChromaDB. Documents not yet in force are excluded."],
        ["Assemble", "The closest passages are placed in a prompt that tells the model to rely only on them and to mark which source supports each statement."],
        ["Explain", "Google's Gemini model writes the explanation. The retrieved passages are shown with it, and section references that cannot be matched to them are flagged."],
        ["Save", "The conversation and its sources are stored in a local SQLite database under your account."],
      ]),
      h("h2", null, "Limits"),
      list("ul", [
        "The knowledge base is a small set of documents; it does not cover every law, amendment, state rule or court decision.",
        "AI explanations can be incomplete or wrong. Check them against the sources.",
        "Your complaint text and recent conversation are sent to Google's Gemini API to generate answers. Leave out ID numbers, bank details and other sensitive data.",
        "The assistant does not file complaints for you.",
      ]),
      alert(DISCLAIMER, "info")),
  );
}
