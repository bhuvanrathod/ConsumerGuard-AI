/* Administrator dashboard. The server checks administrator access on every call. */

import { api } from "../api.js";
import { h, replace, alert, loading, toast, busy, confirmDialog, formatDate } from "../ui.js";

const MENU = [
  ["overview", "/admin", "Overview"],
  ["documents", "/admin/documents", "Documents"],
  ["maintenance", "/admin/maintenance", "Maintenance"],
  ["diagnostics", "/admin/diagnostics", "Retrieval diagnostics"],
  ["users", "/admin/users", "Users"],
];

function table(headings, rows) {
  return h("div", { class: "table-wrap" }, h("table", null,
    h("thead", null, h("tr", null, headings.map((t) => h("th", { scope: "col" }, t)))),
    h("tbody", null, rows.map((row) => h("tr", null, row.map((cell) => h("td", null, cell)))))));
}

/* Fetch data into `target`, with loading, error and retry states. */
async function load(target, call, draw) {
  replace(target, loading());
  const result = await call();
  if (!target.isConnected) return;
  if (!result.ok) {
    replace(target, alert(result.error),
      h("button", { type: "button", class: "btn", onclick: () => load(target, call, draw) }, "Try again"));
    return;
  }
  replace(target, draw(result.data));
}

const PAGES = {
  overview(body) {
    const stats = h("div");
    body.append(stats);
    load(stats, api.adminStats, (data) => [
      h("dl", { class: "stats" }, [
        ["Registered users", data.total_users],
        ["Conversations", data.total_conversations],
        ["Messages", data.total_messages],
        ["Indexed passages", data.chroma_document_count],
      ].map(([label, value]) => h("div", null, h("dt", null, label), h("dd", null, String(value))))),
      !data.chroma_document_count && alert("The knowledge base is empty or unavailable. Check it under Maintenance."),
      h("p", { class: "hint" }, "Only totals are shown. Administrators cannot open users' conversations."),
    ]);
  },

  documents(body) {
    const catalogue = h("div");
    const refresh = () => load(catalogue, api.adminDocuments, (documents) => table(
      ["Document", "Passages", "Type", "Effective", "Status", "Action"],
      documents.map((d) => [
        [h("strong", null, d.document_title || d.filename), h("span", { class: "meta block" }, d.filename)],
        String(d.chunk_count),
        d.source_type === "supplementary_txt" ? "Supplementary" : d.source_type === "admin_upload" ? "Upload" : "Official",
        h("span", { class: "nowrap" }, d.effective_date || "—"),
        d.in_force ? "In force" : "Not yet in force",
        h("button", {
          type: "button", class: "btn btn-small", "aria-label": `Remove ${d.document_title || d.filename}`,
          onclick: async (event) => {
            const button = event.currentTarget;
            const sure = await confirmDialog({
              title: "Remove document",
              message: `Remove “${d.document_title || d.filename}” from the knowledge base? Its file is moved to data/removed/ and can be restored by hand.`,
              confirmLabel: "Remove", danger: true,
            });
            if (!sure) return;
            await busy(button, "Removing…", async () => {
              const result = await api.adminRemove(d.filename);
              toast(result.ok ? `Removed ${d.filename} (${result.data.chunks_removed} passages).` : result.error);
              if (result.ok) refresh();
            });
          },
        }, "Remove"),
      ])));

    const input = (name, label, attributes) => h("div", { class: "field" },
      h("label", { for: `upload-${name}` }, label),
      h("input", { id: `upload-${name}`, name, ...attributes }));
    const problem = h("div", { class: "form-problem" });
    const submit = h("button", { type: "submit", class: "btn btn-primary" }, "Upload and index");
    const form = h("form", {
      class: "panel", novalidate: true,
      onsubmit: async (event) => {
        event.preventDefault();
        replace(problem);
        const data = new FormData(form);
        if (!data.get("file")?.name || !String(data.get("document_title")).trim()) {
          replace(problem, alert("Choose a file and enter its title."));
          return;
        }
        await busy(submit, "Indexing…", async () => {
          const result = await api.adminUpload(data);
          if (!result.ok) {
            replace(problem, alert(result.error));
            return;
          }
          form.reset();
          replace(problem, alert(`Indexed ${result.data.filename} as ${result.data.chunk_count} passages.`, "success"));
          refresh();
        });
      },
    },
      h("h2", null, "Upload a document"),
      h("p", { class: "hint" }, "PDF or UTF-8 text, up to 20 MB. Upload only verified official or clearly attributed material: the assistant will cite it."),
      problem,
      input("file", "Document file", { type: "file", accept: ".pdf,.txt" }),
      h("div", { class: "columns two" },
        input("document_title", "Document title", { type: "text", maxlength: "300" }),
        input("issuing_authority", "Issuing authority (optional)", { type: "text", maxlength: "300" }),
        input("effective_date", "Effective date (optional)", { type: "date" }),
        input("source_page", "Official source URL (optional)", { type: "url", maxlength: "500" })),
      submit);

    body.append(h("h2", null, "Document catalogue"), catalogue, form);
    refresh();
  },

  maintenance(body) {
    const task = ({ title, text, label, confirm, call, success }) => {
      const output = h("div");
      return h("section", { class: "panel" },
        h("h2", null, title), h("p", null, text),
        h("button", {
          type: "button", class: "btn btn-primary",
          onclick: async (event) => {
            const button = event.currentTarget;
            const sure = await confirmDialog({ title, message: confirm, confirmLabel: label });
            if (!sure) return;
            replace(output, loading("Working… this can take several minutes. Keep this page open."));
            await busy(button, "Working…", async () => {
              const result = await call();
              if (!result.ok) {
                replace(output, alert(result.error));
                return;
              }
              replace(output,
                result.data.status === "success"
                  ? alert(success(result.data), "success")
                  : alert("Finished with errors. Review the output below.", "warning"),
                h("pre", { class: "output" }, result.data.output));
            });
          },
        }, label),
        output);
    };
    body.append(
      task({
        title: "Re-ingest the knowledge base",
        text: "Rebuilds the search index from every file in data/raw/. The current index is backed up first. The assistant cannot search while this runs.",
        label: "Re-ingest documents",
        confirm: "Rebuild the search index now? The current index is backed up first.",
        call: api.adminReingest,
        success: (data) => `Re-ingestion complete. Backup: data/${data.backup}`,
      }),
      task({
        title: "Download official source documents",
        text: "Downloads the approved documents listed in data/source_manifest.json. Internet access is required. Re-ingest afterwards to index changes.",
        label: "Download sources",
        confirm: "Download or refresh the official source documents?",
        call: api.adminFetch,
        success: () => "Download finished.",
      }));
  },

  diagnostics(body) {
    const results = h("div");
    const query = h("input", { id: "diag-query", type: "text", maxlength: "5000", placeholder: "e.g. refund for a defective product" });
    const count = h("input", { id: "diag-count", type: "number", min: "1", max: "15", value: "5" });
    const submit = h("button", { type: "submit", class: "btn btn-primary" }, "Run retrieval");
    body.append(
      h("form", {
        class: "panel", novalidate: true,
        onsubmit: async (event) => {
          event.preventDefault();
          const text = query.value.trim();
          const k = Number(count.value);
          if (text.length < 3) { replace(results, alert("Enter at least 3 characters.")); return; }
          if (!Number.isInteger(k) || k < 1 || k > 15) { replace(results, alert("Choose between 1 and 15 passages.")); return; }
          await busy(submit, "Searching…", () => load(results, () => api.adminDiagnostics(text, k), (items) =>
            items.length ? items.map((item) => h("details", { class: "diagnostic" },
              h("summary", null, `${item.rank}. distance ${item.distance.toFixed(3)} · ${[item.source,
                item.page && `PDF page ${item.page}`, item.section && `section/rule ${item.section}`].filter(Boolean).join(" · ")}`),
              h("pre", { class: "output" }, item.excerpt))) : h("p", null, "No passages were returned.")));
        },
      },
        h("p", { class: "hint" }, "Shows the passages retrieval returns for a query, without calling the AI. A lower distance means a closer match."),
        h("div", { class: "field" }, h("label", { for: "diag-query" }, "Query"), query),
        h("div", { class: "field short" }, h("label", { for: "diag-count" }, "Passages"), count),
        submit),
      results);
  },

  users(body) {
    const list = h("div");
    body.append(list);
    load(list, api.adminUsers, (users) => table(
      ["Name", "Email", "Role", "Status", "Registered"],
      users.map((u) => [u.username, u.email, u.is_admin ? "Administrator" : "Consumer",
        u.is_active ? "Active" : "Inactive", formatDate(u.created_at)])));
  },
};

export const admin = (section) => (view, { user, signOut }) => {
  const body = h("div", { class: "admin-body" });
  const heading = MENU.find(([key]) => key === section)[2];
  view.append(h("div", { class: "container admin" },
    h("aside", { class: "admin-menu" },
      h("p", { class: "eyebrow" }, "Admin dashboard"),
      h("nav", { "aria-label": "Admin" }, MENU.map(([key, href, label]) =>
        h("a", { href, "aria-current": key === section ? "page" : null }, label))),
      h("p", { class: "admin-user" }, user.email),
      h("button", { type: "button", class: "btn", onclick: signOut }, "Log out")),
    h("div", null, h("h1", null, heading), body)));
  PAGES[section](body);
};
