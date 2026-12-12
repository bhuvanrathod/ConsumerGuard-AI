/* Assistant state that outlives a single visit to the page, so an answer that
   is being prepared is not lost when the user looks elsewhere. */

import { api } from "../api.js";
import { toast } from "../components/toast.jsx";

const blank = () => ({
  activeId: null,       // conversation to return to from the navigation bar
  conversations: {},    // id -> conversation with messages
  loadErrors: {},       // id -> message
  pending: {},          // id -> question being answered
  errors: {},           // id -> why the last answer failed
  newRequest: null,     // a first complaint being answered
  newError: "",
  search: "",
  historyVersion: 0,    // bump to reload the history list
  scroll: null,         // { id, to: "answer" | "end", token }
});

let state = blank();
let account = 0;        // changes when the signed-in account changes
let view = null;        // { activeId, open(id) } while the assistant is on screen
let scrollToken = 0;
const listeners = new Set();

export const getState = () => state;
export function subscribe(listener) {
  listeners.add(listener);
  return () => listeners.delete(listener);
}
function set(patch) {
  state = { ...state, ...patch };
  listeners.forEach((listener) => listener());
}
const without = (object, key) => {
  const copy = { ...object };
  delete copy[key];
  return copy;
};

export function resetAssistant() {
  account += 1;
  set(blank());
}

export function registerView(next) {
  view = next;
  return () => { if (view === next) view = null; };
}

export function setActive(id) {
  if (id) sessionStorage.setItem("cg-active", String(id));
  else sessionStorage.removeItem("cg-active");
  if (state.activeId !== id) set({ activeId: id });
}

/* Called once the account is known, to restore the open conversation after a refresh. */
export function restoreActive() {
  const stored = Number(sessionStorage.getItem("cg-active")) || null;
  if (stored && !state.activeId) set({ activeId: stored });
}

export const refreshHistory = () => set({ historyVersion: state.historyVersion + 1 });
export const setSearch = (search) => set({ search });

/* A fresh, unsaved conversation. */
export function startNew() {
  sessionStorage.removeItem("cg-draft");
  set({ newRequest: null, newError: "" });
  setActive(null);
}

export async function loadConversation(id) {
  const owner = account;
  const result = await api.conversation(id);
  if (owner !== account) return result;
  if (result.ok) {
    set({
      conversations: { ...state.conversations, [id]: result.data },
      loadErrors: without(state.loadErrors, id),
    });
  } else if (result.status !== 404) {
    set({ loadErrors: { ...state.loadErrors, [id]: result.error } });
  }
  return result;
}

export function forgetConversation(id) {
  set({ conversations: without(state.conversations, id), errors: without(state.errors, id) });
}

export function retitle(id, title) {
  const conversation = state.conversations[id];
  if (conversation) set({ conversations: { ...state.conversations, [id]: { ...conversation, title } } });
}

export async function submitComplaint(text) {
  const owner = account;
  const request = { text };
  set({ newRequest: request, newError: "" });
  // The conversation is saved straight away; list it while the answer is prepared.
  setTimeout(() => owner === account && refreshHistory(), 1500);

  const result = await api.analyse(text);
  if (owner !== account) return;
  const waiting = state.newRequest === request;
  const id = result.data.conversation_id; // also present when a saved request fails
  if (result.ok || id) sessionStorage.removeItem("cg-draft");

  const patch = {};
  if (waiting) patch.newRequest = null;
  if (!result.ok) {
    if (id) patch.errors = { ...state.errors, [id]: result.error };
    else if (waiting) patch.newError = result.error;
  }
  const onNewPage = view && view.activeId === null;
  if (waiting && onNewPage && id) {
    await loadConversation(id);
    if (owner !== account) return;
    set(patch);
    view?.open(id);
  } else {
    set(patch);
    if (waiting && !view && id) setActive(id);
    else if (result.ok) toast("Your analysis is ready in the history list.");
  }
  refreshHistory();
}

/* Ask a follow-up question, or (re)run the analysis of a saved conversation. */
export async function ask(id, text, kind) {
  if (state.pending[id] !== undefined) return;
  const owner = account;
  set({
    pending: { ...state.pending, [id]: text },
    errors: without(state.errors, id),
    scroll: { id, to: "end", token: ++scrollToken },
  });
  const result = kind === "analyse" ? await api.analyse(text, id) : await api.followUp(id, text);
  if (owner !== account) return;
  const fresh = await api.conversation(id);
  if (owner !== account) return;
  // Replace the waiting state and show the saved messages in one step.
  set({
    conversations: fresh.ok ? { ...state.conversations, [id]: fresh.data } : state.conversations,
    pending: without(state.pending, id),
    errors: result.ok ? without(state.errors, id) : { ...state.errors, [id]: result.error },
    scroll: { id, to: result.ok ? "answer" : "end", token: ++scrollToken },
  });
  refreshHistory();
}
