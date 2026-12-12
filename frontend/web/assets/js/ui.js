/* Small interface helpers. Text is always inserted as text, never as markup. */

export const DISCLAIMER =
  "ConsumerGuard AI provides educational legal information. It is not a substitute for " +
  "professional legal advice, and an answer based on your description does not establish " +
  "that any law has been broken.";

/* Create an element: h("a", { href: "/x", class: "y", onclick: fn }, "text", child) */
export function h(tag, attributes, ...children) {
  const element = document.createElement(tag);
  for (const [name, value] of Object.entries(attributes || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (name.startsWith("on")) element.addEventListener(name.slice(2), value);
    else if (name === "class") element.className = value;
    else if (value === true) element.setAttribute(name, "");
    else element.setAttribute(name, value);
  }
  append(element, children);
  return element;
}

export function append(element, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    element.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return element;
}

export function replace(element, ...children) {
  element.replaceChildren();
  return append(element, children);
}

/* Lucide icons (ISC licence), used only on compact controls such as the menu. */
const ICONS = {
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2"/><path d="M12 20v2"/><path d="m4.93 4.93 1.41 1.41"/><path d="m17.66 17.66 1.41 1.41"/><path d="M2 12h2"/><path d="M20 12h2"/><path d="m6.34 17.66-1.41 1.41"/><path d="m19.07 4.93-1.41 1.41"/>',
  moon: '<path d="M20.985 12.486a9 9 0 1 1-9.473-9.472c.405-.022.617.46.402.803a6 6 0 0 0 8.268 8.268c.344-.215.825-.004.803.401"/>',
  menu: '<path d="M4 5h16"/><path d="M4 12h16"/><path d="M4 19h16"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  ellipsis: '<circle cx="12" cy="12" r="1"/><circle cx="19" cy="12" r="1"/><circle cx="5" cy="12" r="1"/>',
};

export function icon(name) {
  const holder = document.createElement("span");
  holder.className = `icon icon-${name}`;
  holder.setAttribute("aria-hidden", "true");
  holder.innerHTML =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="currentColor" ' +
    `stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round">${ICONS[name]}</svg>`;
  return holder;
}

export function pageHeader(eyebrow, title, lead) {
  return h("div", { class: "page-header" },
    h("div", { class: "container" },
      eyebrow && h("p", { class: "eyebrow" }, eyebrow),
      h("h1", null, title),
      lead && h("p", { class: "lead" }, lead)));
}

export function alert(message, kind = "error") {
  return h("div", { class: `alert alert-${kind}`, role: kind === "error" ? "alert" : "note" }, message);
}

export function loading(message = "Loading…") {
  return h("div", { class: "loading", role: "status" },
    h("span", { class: "spinner", "aria-hidden": "true" }), h("span", null, message));
}

export function toast(message) {
  const item = h("div", { class: "toast" }, message);
  document.getElementById("toasts").append(item);
  setTimeout(() => item.remove(), 5000);
}

/* Disable a button and show a working label while `task` runs. */
export async function busy(button, label, task) {
  const original = button.textContent;
  button.disabled = true;
  button.textContent = label;
  try {
    return await task();
  } finally {
    button.disabled = false;
    button.textContent = original;
  }
}

/* ---- Dialogs ---------------------------------------------------------- */

function openDialog(title, body, confirmLabel, { danger = false, read = () => true } = {}) {
  return new Promise((resolve) => {
    let result = null;
    const confirm = h("button", { type: "submit", class: danger ? "btn btn-danger" : "btn btn-primary" }, confirmLabel);
    const cancel = h("button", { type: "button", class: "btn", onclick: () => dialog.close() }, "Cancel");
    const form = h("form", {
      method: "dialog",
      onsubmit: (event) => {
        event.preventDefault();
        const value = read();
        if (value === null) return; // invalid: keep the dialog open
        result = value;
        dialog.close();
      },
    }, h("h2", { id: "dialog-title" }, title), body, h("div", { class: "dialog-actions" }, cancel, confirm));
    const dialog = h("dialog", { class: "dialog", "aria-labelledby": "dialog-title" }, form);
    dialog.addEventListener("close", () => { dialog.remove(); resolve(result); });
    document.body.append(dialog);
    dialog.showModal();
  });
}

export async function confirmDialog({ title, message, confirmLabel, danger = false }) {
  return (await openDialog(title, h("p", null, message), confirmLabel, { danger })) === true;
}

export function promptDialog({ title, label, value, maxLength, confirmLabel }) {
  const input = h("input", { type: "text", id: "dialog-input", maxlength: maxLength, autocomplete: "off" });
  input.value = value;
  const error = h("p", { class: "field-error", role: "alert" });
  const body = h("div", { class: "field" }, h("label", { for: "dialog-input" }, label), input, error);
  const result = openDialog(title, body, confirmLabel, {
    read: () => {
      const text = input.value.trim();
      if (!text) error.textContent = `Enter a ${label.toLowerCase()}.`;
      return text || null;
    },
  });
  input.select();
  return result;
}

/* ---- Dates (the API sends UTC without a zone) ------------------------- */

export function parseTime(value) {
  return new Date(/[zZ]|[+-]\d\d:\d\d$/.test(value) ? value : `${value}Z`);
}

export function formatDate(value) {
  return parseTime(value).toLocaleDateString("en-IN", { day: "numeric", month: "long", year: "numeric" });
}

export function externalLink(url, label) {
  return /^https?:\/\//i.test(url || "")
    ? h("a", { href: url, target: "_blank", rel: "noopener noreferrer" }, label)
    : null;
}
