/* Sign up, log in and administrator login. */

import { api } from "../api.js";
import { h, alert, replace, busy } from "../ui.js";

/* Only return to an address on this site. */
function nextAddress(query, fallback) {
  const next = query.get("next") || "";
  return /^\/(assistant|account)(\?c=\d+)?$/.test(next) ? next : fallback;
}

function field(id, label, type, attributes = {}) {
  const input = h("input", { id, name: id, type, required: true, ...attributes });
  const error = h("p", { class: "field-error", id: `${id}-error` });
  input.setAttribute("aria-describedby", `${id}-error`);
  return { input, error, node: h("div", { class: "field" }, h("label", { for: id }, label), input, error) };
}

function showPasswords(...fields) {
  return h("label", { class: "check" },
    h("input", {
      type: "checkbox",
      onchange: (event) => {
        for (const item of fields) item.input.type = event.target.checked ? "text" : "password";
      },
    }),
    "Show password");
}

function validate(rules) {
  let first = null;
  for (const [item, message] of rules) {
    item.error.textContent = message || "";
    item.input.setAttribute("aria-invalid", String(Boolean(message)));
    if (message && !first) first = item;
  }
  if (first) first.input.focus();
  return !first;
}

const emailProblem = (value) => (/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value) ? "" : "Enter a valid email address.");

function authPage(view, { title, lead, fields, extras, submitLabel, check, send, after, footer, notice }) {
  const problem = h("div", { class: "form-problem" });
  const submit = h("button", { type: "submit", class: "btn btn-primary btn-block" }, submitLabel);
  const form = h("form", {
    novalidate: true,
    onsubmit: async (event) => {
      event.preventDefault();
      replace(problem);
      if (!validate(check())) return;
      await busy(submit, "Please wait…", async () => {
        const result = await send();
        if (result.ok) await after();
        else replace(problem, alert(result.error));
      });
    },
  }, problem, fields.map((item) => item.node), extras, submit);
  view.append(h("div", { class: "auth-page" },
    h("div", { class: "auth-card" },
      h("h1", null, title), h("p", { class: "muted" }, lead), notice, form,
      h("div", { class: "auth-footer" }, footer))));
  fields[0].input.focus({ preventScroll: true });
}

function alreadyIn(view, user, href, label) {
  view.append(h("div", { class: "auth-page" }, h("div", { class: "auth-card" },
    h("h1", null, "You are logged in"), h("p", null, `Signed in as ${user.email}.`),
    h("a", { class: "btn btn-primary btn-block", href }, label))));
}

export function login(view, { user, query, signedIn }) {
  if (user) return alreadyIn(view, user, "/assistant", "Open the assistant");
  const email = field("email", "Email address", "email", { autocomplete: "email" });
  const password = field("password", "Password", "password", { autocomplete: "current-password" });
  authPage(view, {
    title: "Log in",
    lead: "Access your complaints and saved conversations.",
    fields: [email, password],
    extras: showPasswords(password),
    submitLabel: "Log in",
    check: () => [[email, emailProblem(email.input.value.trim())],
      [password, password.input.value ? "" : "Enter your password."]],
    send: () => api.login({ email: email.input.value.trim(), password: password.input.value }),
    after: () => signedIn(nextAddress(query, "/assistant")),
    footer: [
      h("p", null, "New here? ", h("a", { href: "/signup" }, "Create an account")),
      h("p", null, h("a", { href: "/admin/login" }, "Administrator login")),
    ],
  });
}

export function signup(view, { user, signedIn }) {
  if (user) return alreadyIn(view, user, "/assistant", "Open the assistant");
  const name = field("name", "Full name", "text", { autocomplete: "name", maxlength: "100" });
  const email = field("email", "Email address", "email", { autocomplete: "email" });
  const password = field("password", "Password", "password", { autocomplete: "new-password" });
  const repeat = field("confirm", "Confirm password", "password", { autocomplete: "new-password" });
  authPage(view, {
    title: "Sign up",
    lead: "Create an account to analyse complaints and keep your history private.",
    fields: [name, email, password, repeat],
    extras: [h("p", { class: "hint" }, "Use at least 6 characters."), showPasswords(password, repeat)],
    submitLabel: "Create account",
    check: () => [
      [name, name.input.value.trim().length >= 2 ? "" : "Enter your name (at least 2 characters)."],
      [email, emailProblem(email.input.value.trim())],
      [password, password.input.value.length >= 6 ? "" : "Use a password of at least 6 characters."],
      [repeat, repeat.input.value === password.input.value ? "" : "The passwords do not match."],
    ],
    send: () => api.register({
      email: email.input.value.trim(), username: name.input.value.trim(), password: password.input.value,
    }),
    after: () => signedIn("/assistant"),
    footer: h("p", null, "Already have an account? ", h("a", { href: "/login" }, "Log in")),
  });
}

export function adminLogin(view, { user, signedIn }) {
  if (user && user.is_admin) return alreadyIn(view, user, "/admin", "Open the dashboard");
  const email = field("email", "Administrator email", "email", { autocomplete: "email" });
  const password = field("password", "Password", "password", { autocomplete: "current-password" });
  authPage(view, {
    title: "Administrator login",
    lead: "For people who manage the knowledge base.",
    notice: user && alert(`You are signed in as ${user.email}, which is not an administrator account.`, "info"),
    fields: [email, password],
    extras: showPasswords(password),
    submitLabel: "Log in to dashboard",
    check: () => [[email, emailProblem(email.input.value.trim())],
      [password, password.input.value ? "" : "Enter your password."]],
    send: () => api.adminLogin({ email: email.input.value.trim(), password: password.input.value }),
    after: () => signedIn("/admin"),
    footer: h("p", null, h("a", { href: "/login" }, "Back to user login")),
  });
}
