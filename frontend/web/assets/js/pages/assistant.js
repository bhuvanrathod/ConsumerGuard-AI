/* AI Complaint Assistant: chat history, new conversation, analysis, follow-up
   questions and complaint draft downloads. */

import { api } from "../api.js";
import {
  h, icon, replace, alert, loading, toast, busy, confirmDialog, promptDialog, parseTime, DISCLAIMER,
} from "../ui.js";
import { markdown, splitSections, plainDraft } from "../markdown.js";

const MIN_CHARS = 10;
const EXAMPLES = [
  ["Defective phone", "I purchased a smartphone online for ₹25,000. After 10 days, it stopped working. The seller refuses to replace or repair it. What are my rights?"],
  ["Refund refused", "I returned a pair of shoes within the return window but the online store has refused to refund my ₹4,500 for over a month. What can I do?"],
  ["Delayed delivery", "I paid ₹18,000 for furniture that was promised in two weeks. It has been two months, the seller keeps postponing delivery and will not return my money."],
];
const FOLLOW_UPS = [
  "Can I request a refund?",
  "Can the seller refuse a replacement?",
  "What documents should I keep?",
  "How do I approach the National Consumer Helpline?",
];
const GROUPS = ["Today", "Yesterday", "Previous 7 days", "Older"];

/* ---- State that outlives a single visit to the page --------------------- */

const requests = new Map(); // conversation id -> text being answered
const errors = new Map();   // conversation id -> last error
let newRequest = null;      // a first complaint that is being answered
let newError = "";
let search = "";
let generation = 0;         // changes when the signed-in account changes
let screen = null;          // the assistant page currently on screen

export function resetAssistant() {
  requests.clear();
  errors.clear();
  newRequest = null;
  newError = "";
  search = "";
  generation += 1;
}

/* Where the "AI Assistant" navigation link leads: the open conversation. */
export function assistantAddress() {
  const id = sessionStorage.getItem("cg-active");
  return id ? `/assistant?c=${id}` : "/assistant";
}

const store = {
  get: (key) => sessionStorage.getItem(key) || "",
  set: (key, value) => (value ? sessionStorage.setItem(key, value) : sessionStorage.removeItem(key)),
};

/* ---- Requests to the AI ------------------------------------------------- */

async function submitComplaint(text) {
  const request = { text };
  const account = generation;
  newRequest = request;
  newError = "";
  if (screen) screen.show();
  // The conversation is saved straight away; list it while the answer is prepared.
  setTimeout(() => screen && screen.loadHistory(), 1500);

  const result = await api.analyse(text);
  if (account !== generation) return;
  const stillWaiting = newRequest === request;
  if (stillWaiting) newRequest = null;
  const id = result.data.conversation_id; // also present when a saved request fails
  if (result.ok || id) store.set("cg-draft", "");
  if (!result.ok) {
    if (id) errors.set(id, result.error);
    else if (stillWaiting) newError = result.error;
  }
  if (!screen) {
    if (stillWaiting && id) store.set("cg-active", String(id));
    return;
  }
  if (stillWaiting && screen.activeId === null) {
    if (id) screen.open(id, { replaceEntry: true });
    else screen.show();
  } else {
    if (result.ok) toast("Your analysis is ready in the history list.");
    screen.loadHistory();
  }
}

async function ask(id, text, kind) {
  if (requests.has(id)) return;
  const account = generation;
  requests.set(id, text);
  errors.delete(id);
  if (screen && screen.activeId === id) screen.show({ toEnd: true });

  const result = kind === "analyse" ? await api.analyse(text, id) : await api.followUp(id, text);
  if (account !== generation) return;
  requests.delete(id);
  if (!result.ok) errors.set(id, result.error);
  if (!screen) return;
  if (screen.activeId === id) screen.show({ toAnswer: result.ok, toEnd: !result.ok });
  screen.loadHistory();
}

/* ---- Rendering of one conversation -------------------------------------- */

function userMessage(text) {
  return h("article", { class: "message message-user" },
    h("p", { class: "speaker" }, "You"), h("p", { class: "user-text" }, text));
}

function parseSources(json) {
  try {
    const data = JSON.parse(json || "[]");
    return Array.isArray(data) ? data : [];
  } catch (error) {
    return [];
  }
}

function sourcePanel(sources) {
  if (!sources.length) return null;
  const passages = sources.reduce((total, s) => total + (s.passages || []).length, 0);
  const plural = (n, word) => `${n} ${word}${n === 1 ? "" : "s"}`;
  const badge = (type) => type === "supplementary_txt" ? "Supplementary note"
    : type === "admin_upload" ? "Administrator upload" : "Official publication";
  return h("details", { class: "sources" },
    h("summary", null, `Sources: ${plural(sources.length, "document")}${passages ? `, ${plural(passages, "passage")}` : ""}`),
    h("p", { class: "hint" }, "Retrieved legal evidence: verbatim extracts from the knowledge base. " +
      "The explanation outside this box is AI-generated. Section numbers are detected from the document text."),
    sources.map((source) => h("section", { class: "source" },
      h("h4", null, source.document_title || source.source, " ", h("span", { class: "badge" }, badge(source.source_type))),
      h("p", { class: "meta" },
        [source.issuing_authority, source.gazette_reference,
          source.effective_date && `Effective ${source.effective_date}`].filter(Boolean).join(" · "),
        /^https?:\/\//i.test(source.source_page || "") && [" · ",
          h("a", { href: source.source_page, target: "_blank", rel: "noopener noreferrer" }, "Official source page")]),
      (source.passages || []).map((p) => h("div", { class: "passage" },
        h("p", { class: "passage-ref" },
          [p.ref && `Source ${p.ref}`, p.page && `PDF page ${p.page}`,
            p.section && `${p.section_label || "Section"} ${p.section}`].filter(Boolean).join(" · ")),
        h("blockquote", null, p.excerpt || ""))))));
}

function notices(message) {
  const list = [];
  if (message.context_quality === "none") {
    list.push("No legal passages were retrieved for this answer, so treat it as general information only.");
  } else if (message.context_quality === "weak") {
    list.push("The knowledge base has no closely matching passage for this question. Check the sources before relying on the answer.");
  }
  if ((message.unverified_references || []).length) {
    list.push(`Could not match these references to the retrieved passages: ${message.unverified_references.join(", ")}. Verify them in the official text.`);
  }
  return list.map((text) => alert(text, "warning"));
}

async function download(button, text, format) {
  if (!text.trim()) {
    toast("The draft is empty.");
    return;
  }
  await busy(button, "Preparing…", async () => {
    const result = await api.exportDraft(text, format);
    if (!result.ok) {
      toast(result.error);
      return;
    }
    const url = URL.createObjectURL(result.data);
    const link = h("a", { href: url, download: `consumer-complaint-draft.${format}` });
    document.body.append(link);
    link.click();
    link.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });
}

function draftEditor(body, messageId) {
  const key = `cg-letter-${messageId}`;
  const area = h("textarea", {
    class: "draft-text", id: `draft-${messageId}`, rows: "16", maxlength: "20000",
    oninput: () => store.set(key, area.value),
  });
  area.value = store.get(key) || plainDraft(body);
  const format = (label, type) => h("button", {
    type: "button", class: "btn", onclick: (event) => download(event.currentTarget, area.value, type),
  }, label);
  return h("div", { class: "draft" },
    h("label", { class: "hint", for: `draft-${messageId}` },
      "Replace the [square bracket] placeholders with your details. Your edits are included in the download."),
    area,
    h("div", { class: "download-row" },
      h("span", { class: "download-label" }, "Download draft:"),
      format("PDF", "pdf"), format("Word", "docx"), format("Text", "txt"),
      h("button", {
        type: "button", class: "btn btn-quiet",
        onclick: async () => {
          try {
            await navigator.clipboard.writeText(area.value);
            toast("Draft copied.");
          } catch (error) {
            area.select();
            toast("Press Ctrl+C to copy the selected draft.");
          }
        },
      }, "Copy")));
}

function analysis(message) {
  const { preamble, sections } = splitSections(message.content);
  if (!sections.length) return markdown(message.content);
  return [
    preamble && markdown(preamble),
    sections.map(({ key, title, body }) => {
      if (key === "important disclaimer") {
        return alert(body.replace(/\*/g, "").replace(/\s+/g, " ").trim() || DISCLAIMER, "info");
      }
      const isDraft = key === "complaint draft";
      return h("section", { class: "answer-section", id: isDraft ? "complaint-draft" : null },
        h("h3", null, title),
        !body ? h("p", { class: "hint" }, "The assistant returned nothing for this section.")
          : isDraft ? draftEditor(body, message.id) : markdown(body));
    }),
  ];
}

function assistantMessage(message, first) {
  return h("article", { class: "message message-assistant", "data-message": message.id },
    h("p", { class: "speaker" }, "ConsumerGuard AI · generated explanation"),
    first ? analysis(message) : markdown(message.content),
    notices(message),
    sourcePanel(parseSources(message.sources_json)));
}

/* A text box that sends on Enter (Shift+Enter starts a new line). */
function composer(id, disabled) {
  const key = `cg-question-${id}`;
  const input = h("textarea", {
    id: "follow-up", rows: "2", maxlength: "2000", disabled,
    placeholder: "Ask a follow-up question about this complaint",
    "aria-label": "Follow-up question",
    oninput: () => store.set(key, input.value),
    onkeydown: (event) => {
      if (event.key === "Enter" && !event.shiftKey && !event.isComposing) {
        event.preventDefault();
        form.requestSubmit();
      }
    },
  });
  input.value = store.get(key);
  const form = h("form", {
    class: "composer",
    onsubmit: (event) => {
      event.preventDefault();
      const text = input.value.trim();
      if (text.length < 2) {
        toast("Type your question first.");
        return;
      }
      store.set(key, "");
      ask(id, text, "followup");
    },
  }, input, h("button", { type: "submit", class: "btn btn-primary", disabled }, "Send"));
  return form;
}

/* Bring part of the conversation into view. Where the conversation has its own
   scroll area, only that area moves, so the toolbar and history stay in place. */
function reveal(element) {
  if (!element) return;
  const area = element.closest(".chat-scroll");
  if (area && getComputedStyle(area).overflowY === "auto") {
    const offset = element.getBoundingClientRect().top - area.getBoundingClientRect().top;
    area.scrollTo({ top: area.scrollTop + offset - 12, behavior: "smooth" });
  } else {
    element.scrollIntoView({ behavior: "smooth", block: "start" });
  }
}

/* ---- The page ----------------------------------------------------------- */

export function assistant(view, { query, navigate }) {
  const raw = query.get("c") || "";
  const activeId = /^\d+$/.test(raw) ? Number(raw) : null;
  store.set("cg-active", activeId === null ? "" : String(activeId));

  let historySequence = 0;
  let chatSequence = 0;
  let searchTimer = null;

  const list = h("div", { class: "history-list" });
  const content = h("div", { class: "chat-content" });
  const footer = h("div", { class: "chat-footer" });
  const backdrop = h("div", { class: "drawer-backdrop", onclick: () => layout.classList.remove("drawer-open") });

  const searchBox = h("input", {
    type: "search", placeholder: "Search conversations", "aria-label": "Search conversations", maxlength: "200",
    oninput: () => {
      search = searchBox.value.trim();
      clearTimeout(searchTimer);
      searchTimer = setTimeout(loadHistory, 250);
    },
  });
  searchBox.value = search;

  const newConversation = () => {
    newRequest = null;
    newError = "";
    store.set("cg-draft", "");
    navigate("/assistant");
    window.scrollTo(0, 0);
  };

  const wide = window.matchMedia("(min-width: 901px)");
  const toggleHistory = () => {
    if (wide.matches) {
      const hidden = layout.classList.toggle("history-hidden");
      localStorage.setItem("cg-history", hidden ? "hidden" : "shown");
    } else {
      layout.classList.toggle("drawer-open");
    }
    describeToggle();
  };
  const historyButton = h("button", { type: "button", class: "btn history-toggle", onclick: toggleHistory });
  function describeToggle() {
    const visible = wide.matches
      ? !layout.classList.contains("history-hidden") : layout.classList.contains("drawer-open");
    historyButton.textContent = wide.matches ? (visible ? "Hide history" : "Show history") : "History";
    historyButton.setAttribute("aria-expanded", String(visible));
  }

  const title = h("h1", { class: "chat-title" }, "AI Complaint Assistant");
  const draftJump = h("button", {
    type: "button", class: "btn", hidden: true,
    onclick: () => reveal(document.getElementById("complaint-draft")),
  }, "Complaint draft");

  const sidebar = h("aside", { class: "history", "aria-label": "Chat history" },
    h("div", { class: "history-top" },
      h("button", { type: "button", class: "btn btn-primary btn-block", onclick: newConversation }, "New conversation"),
      h("button", {
        type: "button", class: "icon-button drawer-close", "aria-label": "Close history",
        onclick: () => { layout.classList.remove("drawer-open"); describeToggle(); },
      }, icon("x"))),
    searchBox, list);

  const layout = h("div", { class: "assistant" },
    sidebar, backdrop,
    h("div", { class: "chat" },
      h("div", { class: "chat-bar" },
        historyButton, title,
        h("div", { class: "chat-bar-actions" }, draftJump,
          h("button", { type: "button", class: "btn new-in-bar", onclick: newConversation }, "New conversation"))),
      h("div", { class: "chat-scroll" }, content, footer)));
  if (localStorage.getItem("cg-history") === "hidden") layout.classList.add("history-hidden");
  view.append(layout);
  describeToggle();
  wide.addEventListener("change", describeToggle);

  /* ---- History list ---- */

  function groupOf(updated) {
    const start = (date) => new Date(date.getFullYear(), date.getMonth(), date.getDate());
    const days = Math.round((start(new Date()) - start(parseTime(updated))) / 86400000);
    if (days <= 0) return GROUPS[0];
    if (days === 1) return GROUPS[1];
    return days <= 7 ? GROUPS[2] : GROUPS[3];
  }

  function closeRowMenus() {
    for (const menu of list.querySelectorAll(".row-menu")) menu.remove();
    for (const button of list.querySelectorAll(".row-button")) button.setAttribute("aria-expanded", "false");
  }

  async function rename(conversation) {
    const value = await promptDialog({
      title: "Rename conversation", label: "Title", value: conversation.title,
      maxLength: "255", confirmLabel: "Save",
    });
    if (value === null) return;
    const result = await api.rename(conversation.id, value);
    if (!result.ok) toast(result.error);
    loadHistory();
    if (result.ok && conversation.id === activeId) title.textContent = result.data.title;
  }

  async function remove(conversation) {
    const sure = await confirmDialog({
      title: "Delete conversation",
      message: `Delete “${conversation.title}” and all of its messages? This cannot be undone.`,
      confirmLabel: "Delete", danger: true,
    });
    if (!sure) return;
    const result = await api.remove(conversation.id);
    if (!result.ok && result.status !== 404) {
      toast(result.error);
      return;
    }
    errors.delete(conversation.id);
    toast("Conversation deleted.");
    if (conversation.id === activeId) {
      store.set("cg-active", "");
      navigate("/assistant", { replaceEntry: true });
    } else {
      loadHistory();
    }
  }

  function row(conversation) {
    const active = conversation.id === activeId;
    const item = h("li", { class: active ? "history-item active" : "history-item" },
      h("a", {
        href: `/assistant?c=${conversation.id}`, title: conversation.title,
        "aria-current": active ? "true" : null,
      }, conversation.title));
    const button = h("button", {
      type: "button", class: "icon-button row-button", "aria-expanded": "false",
      "aria-label": `Actions for ${conversation.title}`,
      onclick: (event) => {
        event.stopPropagation();
        const open = button.getAttribute("aria-expanded") === "true";
        closeRowMenus();
        if (open) return;
        button.setAttribute("aria-expanded", "true");
        item.append(h("div", { class: "menu-panel row-menu" },
          h("button", { type: "button", onclick: () => { closeRowMenus(); rename(conversation); } }, "Rename"),
          h("button", { type: "button", class: "danger", onclick: () => { closeRowMenus(); remove(conversation); } }, "Delete")));
      },
    }, icon("ellipsis"));
    item.append(button);
    return item;
  }

  async function loadHistory() {
    const sequence = ++historySequence;
    const result = await api.conversations(search);
    if (sequence !== historySequence || !list.isConnected) return;
    if (!result.ok) {
      replace(list, h("p", { class: "history-empty" }, result.error),
        h("button", { type: "button", class: "btn", onclick: loadHistory }, "Try again"));
      return;
    }
    if (!result.data.length) {
      replace(list, h("p", { class: "history-empty" },
        search ? "No conversations match your search." : "Your conversations will appear here."));
      return;
    }
    replace(list, GROUPS.map((group) => {
      const members = result.data.filter((c) => groupOf(c.updated_at) === group);
      return members.length
        ? h("section", null, h("h2", null, group), h("ul", null, members.map(row))) : null;
    }));
  }

  /* ---- New conversation ---- */

  function showNew() {
    title.textContent = "AI Complaint Assistant";
    draftJump.hidden = true;
    replace(footer);
    if (newRequest) {
      replace(content, userMessage(newRequest.text),
        loading("Searching the legal knowledge base and preparing your analysis…"));
      return;
    }
    const problem = h("div", { class: "form-problem" }, newError && alert(newError));
    const counter = h("span", { class: "hint" });
    const area = h("textarea", {
      id: "complaint", rows: "8", maxlength: "5000",
      placeholder: `Example: ${EXAMPLES[0][1]}`,
      oninput: () => update(),
    });
    area.value = store.get("cg-draft");
    function update() {
      store.set("cg-draft", area.value);
      counter.textContent = `${area.value.length} / 5000`;
    }
    update();
    const form = h("form", {
      class: "new-complaint", novalidate: true,
      onsubmit: (event) => {
        event.preventDefault();
        const text = area.value.trim();
        if (!text) replace(problem, alert("Please describe your complaint before submitting."));
        else if (text.length < MIN_CHARS) replace(problem, alert(`Please add more detail (at least ${MIN_CHARS} characters).`));
        else submitComplaint(text);
      },
    },
      h("h2", null, "Describe your complaint"),
      h("p", { class: "muted" }, "Say what you bought or booked, from whom, when, how much you paid, what went wrong and how the business responded."),
      problem,
      h("label", { for: "complaint" }, "Your complaint"), area,
      h("div", { class: "form-row" }, counter,
        h("button", { type: "submit", class: "btn btn-primary" }, "Analyse complaint")),
      h("div", { class: "examples" },
        h("span", null, "Start from an example:"),
        EXAMPLES.map(([label, text]) => h("button", {
          type: "button", class: "text-button",
          onclick: () => { area.value = text; update(); area.focus(); },
        }, label))),
      h("p", { class: "fine" }, DISCLAIMER));
    replace(content, form);
  }

  /* ---- Saved conversation ---- */

  async function showConversation({ toAnswer = false, toEnd = false } = {}) {
    const sequence = ++chatSequence;
    if (!content.childElementCount) replace(content, loading("Opening conversation…"));
    const result = await api.conversation(activeId);
    if (sequence !== chatSequence || !content.isConnected) return;
    if (result.status === 404) {
      store.set("cg-active", "");
      toast("That conversation was not found.");
      navigate("/assistant", { replaceEntry: true });
      return;
    }
    if (!result.ok) {
      replace(footer);
      replace(content, alert(result.error),
        h("button", { type: "button", class: "btn", onclick: () => showConversation() }, "Try again"));
      return;
    }

    const conversation = result.data;
    const messages = conversation.messages;
    title.textContent = conversation.title;
    let answered = false;
    const nodes = messages.map((message) => {
      if (message.role === "user") return userMessage(message.content);
      const node = assistantMessage(message, !answered);
      answered = true;
      return node;
    });

    const last = messages[messages.length - 1];
    const unanswered = Boolean(last) && last.role === "user";
    const sending = requests.get(activeId);
    const below = [];
    if (sending !== undefined) {
      if (!(unanswered && last.content === sending)) nodes.push(userMessage(sending));
      nodes.push(loading("Retrieving relevant provisions and preparing a reply…"));
    } else {
      const error = errors.get(activeId);
      if (error) below.push(alert(error));
      const retryText = unanswered ? last.content
        : !answered ? conversation.original_complaint : "";
      if (retryText) {
        if (unanswered && !error) below.push(h("p", { class: "muted" }, "This message has not received a reply yet."));
        below.push(h("button", {
          type: "button", class: "btn btn-primary",
          onclick: () => ask(activeId, retryText, answered ? "followup" : "analyse"),
        }, unanswered ? "Generate response" : "Analyse this complaint"));
      } else if (!answered) {
        below.push(h("p", { class: "muted" }, "This conversation is empty. Start a new conversation to submit a complaint."));
      }
    }
    replace(content, nodes, below);
    draftJump.hidden = !content.querySelector("#complaint-draft");

    if (answered) {
      const asked = new Set(messages.filter((m) => m.role === "user").map((m) => m.content));
      const suggestions = FOLLOW_UPS.filter((q) => !asked.has(q));
      replace(footer,
        sending === undefined && !unanswered && suggestions.length > 0 && h("div", { class: "follow-ups" },
          h("h2", null, "Suggested follow-up questions"),
          h("ul", null, suggestions.map((question) => h("li", null,
            h("button", { type: "button", class: "text-button", onclick: () => ask(activeId, question, "followup") }, question))))),
        composer(activeId, sending !== undefined),
        h("p", { class: "fine" }, DISCLAIMER));
    } else {
      replace(footer);
    }

    if (toAnswer) {
      const answers = content.querySelectorAll(".message-assistant");
      reveal(answers[answers.length - 1]);
    } else if (toEnd) {
      reveal(content.lastElementChild);
    }
  }

  screen = {
    activeId,
    loadHistory,
    show: (options) => (activeId === null ? showNew() : showConversation(options)),
    open: (id, options) => navigate(`/assistant?c=${id}`, options),
  };
  const mine = screen;
  loadHistory();
  mine.show();

  const outsideClick = (event) => {
    if (!event.target.closest(".row-menu")) closeRowMenus();
  };
  const escape = (event) => {
    if (event.key !== "Escape") return;
    closeRowMenus();
    layout.classList.remove("drawer-open");
    describeToggle();
  };
  document.addEventListener("click", outsideClick);
  document.addEventListener("keydown", escape);

  return () => {
    clearTimeout(searchTimer);
    wide.removeEventListener("change", describeToggle);
    document.removeEventListener("click", outsideClick);
    document.removeEventListener("keydown", escape);
    if (screen === mine) screen = null;
  };
}
