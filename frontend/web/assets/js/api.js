/* Calls to the ConsumerGuard backend. Every call resolves to
   { ok, status, data, error, code } and never throws. */

const CLIENT = { "X-Requested-With": "ConsumerGuard" };
const AI_TIMEOUT = 180000;

let onUnauthorised = () => {};
export function whenSessionEnds(handler) { onUnauthorised = handler; }

function readError(body) {
  const detail = body && body.detail !== undefined ? body.detail : body;
  if (Array.isArray(detail)) {
    // Request validation errors.
    const messages = detail.map((item) => {
      const field = String((item.loc || ["input"]).slice(-1)[0]).replace(/_/g, " ");
      const message = String(item.msg || "is invalid").replace(/^Value error, /, "");
      return `${field.charAt(0).toUpperCase()}${field.slice(1)}: ${message}`;
    });
    return { error: messages.join(" "), code: "validation", detail: {} };
  }
  if (detail && typeof detail === "object") {
    return { error: detail.message || "The request failed.", code: detail.code || "", detail };
  }
  return { error: String(detail || "The request failed."), code: "", detail: {} };
}

async function request(method, path, options = {}) {
  const { json, form, timeout = 20000, blob = false, sessionCheck = true } = options;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeout);
  const init = { method, headers: { ...CLIENT }, credentials: "same-origin", signal: controller.signal };
  if (json !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(json);
  } else if (form) {
    init.body = form;
  }

  try {
    const response = await fetch(path, init);
    if (response.status === 204) return { ok: true, status: 204, data: {}, error: "", code: "" };
    if (response.ok && blob) {
      return { ok: true, status: response.status, data: await response.blob(), error: "", code: "" };
    }
    let body;
    try {
      body = await response.json();
    } catch (error) {
      return { ok: false, status: response.status, data: {}, code: "bad_response",
        error: "The server sent an unreadable response." };
    }
    if (response.ok) return { ok: true, status: response.status, data: body, error: "", code: "" };
    if (response.status === 401 && sessionCheck) onUnauthorised();
    const problem = readError(body);
    return { ok: false, status: response.status, data: problem.detail, error: problem.error, code: problem.code };
  } catch (error) {
    const timedOut = error.name === "AbortError";
    return {
      ok: false, status: 0, data: {}, code: timedOut ? "timeout" : "offline",
      error: timedOut
        ? "The server took too long to respond. Please try again."
        : "Cannot reach the ConsumerGuard server. Check that it is running and your connection.",
    };
  } finally {
    clearTimeout(timer);
  }
}

const noSessionCheck = { sessionCheck: false }; // a 401 here means wrong credentials

export const api = {
  session: () => request("GET", "/api/auth/session"),
  register: (json) => request("POST", "/api/auth/register", { json, ...noSessionCheck }),
  login: (json) => request("POST", "/api/auth/login", { json, ...noSessionCheck }),
  adminLogin: (json) => request("POST", "/api/auth/admin-login", { json, ...noSessionCheck }),
  logout: () => request("POST", "/api/auth/logout"),

  conversations: (search) =>
    request("GET", "/api/conversations" + (search ? `?q=${encodeURIComponent(search)}` : "")),
  conversation: (id) => request("GET", `/api/conversations/${id}`),
  rename: (id, title) => request("PUT", `/api/conversations/${id}/rename`, { json: { title } }),
  remove: (id) => request("DELETE", `/api/conversations/${id}`),

  analyse: (complaint, conversationId) => request("POST", "/api/chat/analyse", {
    json: { complaint, conversation_id: conversationId || null }, timeout: AI_TIMEOUT }),
  followUp: (conversationId, question) => request("POST", "/api/chat/followup", {
    json: { conversation_id: conversationId, followup_question: question }, timeout: AI_TIMEOUT }),
  exportDraft: (text, format) =>
    request("POST", "/api/drafts/export", { json: { text, format }, blob: true, timeout: 60000 }),

  sources: () => request("GET", "/api/sources", { timeout: 60000 }),

  adminStats: () => request("GET", "/api/admin/stats", { timeout: 60000 }),
  adminDocuments: () => request("GET", "/api/admin/documents", { timeout: 60000 }),
  adminUpload: (form) => request("POST", "/api/admin/documents", { form, timeout: 360000 }),
  adminRemove: (name) =>
    request("DELETE", `/api/admin/documents/${encodeURIComponent(name)}`, { timeout: 60000 }),
  adminReingest: () => request("POST", "/api/admin/reingest", { timeout: 600000 }),
  adminFetch: () => request("POST", "/api/admin/fetch-sources", { timeout: 240000 }),
  adminDiagnostics: (query, k) =>
    request("POST", "/api/admin/diagnostics", { json: { query, k }, timeout: 120000 }),
  adminUsers: () => request("GET", "/api/admin/users"),
};
