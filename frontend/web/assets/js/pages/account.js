/* My account. */

import { api } from "../api.js";
import { h, pageHeader, formatDate, parseTime } from "../ui.js";

export function account(view, { user, signOut }) {
  const count = h("td", null, "…");
  const row = (label, value) => h("tr", null, h("th", { scope: "row" }, label), h("td", null, value));
  view.append(
    pageHeader("Your account", "My account", "Your details and privacy."),
    h("section", { class: "section" }, h("div", { class: "container narrow" },
      h("h2", null, "Account information"),
      h("div", { class: "table-wrap" }, h("table", { class: "details-table" }, h("tbody", null,
        row("Name", user.username),
        row("Email", user.email),
        row("Account type", user.is_admin ? "Administrator" : "Consumer"),
        row("Member since", formatDate(user.created_at)),
        user.last_login && row("Last login", parseTime(user.last_login).toLocaleString("en-IN")),
        h("tr", null, h("th", { scope: "row" }, "Saved conversations"), count)))),
      h("h2", null, "Privacy"),
      h("p", null, "Your conversations are visible only to your account. Administrators can see account details and totals, not what you wrote. You can delete a conversation from the chat history."),
      h("div", { class: "actions" },
        h("a", { class: "btn", href: "/assistant" }, "Open the assistant"),
        h("button", { type: "button", class: "btn btn-danger", onclick: signOut }, "Log out")))),
  );
  api.conversations("").then((result) => {
    count.textContent = result.ok ? String(result.data.length) : "Unavailable";
  });
}
