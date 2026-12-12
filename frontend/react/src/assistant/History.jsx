/* Chat history: new conversation, search, date groups, rename and delete. */

import { useEffect, useState, useSyncExternalStore } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Ellipsis, Plus, Search, X } from "lucide-react";

import { api } from "../api.js";
import { toast } from "../components/toast.jsx";
import { ConfirmDialog, Dropdown, PromptDialog } from "../components/ui.jsx";
import { dateGroup, GROUPS } from "../lib/format.js";
import {
  forgetConversation, getState, refreshHistory, retitle, setActive, setSearch, subscribe,
} from "./store.js";

function useHistory() {
  const { search, historyVersion } = useSyncExternalStore(subscribe, getState);
  const [result, setResult] = useState(null);
  useEffect(() => {
    let current = true;
    const timer = setTimeout(async () => {
      const response = await api.conversations(search.trim());
      if (current) setResult({ ...response, search });
    }, search ? 250 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [search, historyVersion]);
  return result;
}

export default function History({ activeId, onNew, onClose }) {
  const { search } = useSyncExternalStore(subscribe, getState);
  const result = useHistory();
  const navigate = useNavigate();
  const [renaming, setRenaming] = useState(null);
  const [deleting, setDeleting] = useState(null);

  const rename = async (title) => {
    const { id } = renaming;
    setRenaming(null);
    const response = await api.rename(id, title);
    if (response.ok) retitle(id, response.data.title);
    else toast(response.error);
    refreshHistory();
  };

  const remove = async () => {
    const { id } = deleting;
    setDeleting(null);
    const response = await api.remove(id);
    if (!response.ok && response.status !== 404) {
      toast(response.error);
      return;
    }
    toast("Conversation deleted.");
    if (id === activeId) {
      setActive(null);
      navigate("/assistant", { replace: true });
    }
    forgetConversation(id);
    refreshHistory();
  };

  let list;
  if (!result) list = <p className="history-empty">Loading…</p>;
  else if (!result.ok) {
    list = (
      <div className="history-empty">
        <p>{result.error}</p>
        <button type="button" className="btn btn-small" onClick={refreshHistory}>Try again</button>
      </div>
    );
  } else if (!result.data.length) {
    list = <p className="history-empty">{result.search ? "No conversations match your search." : "Your conversations will appear here."}</p>;
  } else {
    list = GROUPS.map((group) => {
      const members = result.data.filter((c) => dateGroup(c.updated_at) === group);
      if (!members.length) return null;
      return (
        <section key={group}>
          <h2>{group}</h2>
          <ul>
            {members.map((conversation) => {
              const active = conversation.id === activeId;
              return (
                <li key={conversation.id} className={active ? "history-item active" : "history-item"}>
                  <Link to={`/assistant?c=${conversation.id}`} title={conversation.title}
                    aria-current={active ? "true" : undefined} onClick={onClose}>
                    {conversation.title}
                  </Link>
                  <Dropdown className="icon-button row-button" panelClass="row-menu"
                    aria-label={`Actions for ${conversation.title}`}
                    trigger={<Ellipsis aria-hidden="true" />}>
                    {(close) => (
                      <>
                        <button type="button" onClick={() => { close(); setRenaming(conversation); }}>Rename</button>
                        <button type="button" className="danger" onClick={() => { close(); setDeleting(conversation); }}>Delete</button>
                      </>
                    )}
                  </Dropdown>
                </li>
              );
            })}
          </ul>
        </section>
      );
    });
  }

  return (
    <aside className="history" aria-label="Chat history">
      <div className="history-top">
        <button type="button" className="btn btn-primary btn-block" onClick={onNew}>
          <Plus aria-hidden="true" /> New conversation
        </button>
        <button type="button" className="icon-button drawer-close" aria-label="Close history" onClick={onClose}>
          <X aria-hidden="true" />
        </button>
      </div>
      <div className="search-box">
        <Search aria-hidden="true" />
        <input type="search" value={search} maxLength="200" placeholder="Search conversations"
          aria-label="Search conversations" onChange={(event) => setSearch(event.target.value)} />
      </div>
      <div className="history-list">{list}</div>

      {renaming && (
        <PromptDialog title="Rename conversation" label="Title" initial={renaming.title} maxLength="255"
          confirmLabel="Save" onConfirm={rename} onCancel={() => setRenaming(null)} />
      )}
      {deleting && (
        <ConfirmDialog title="Delete conversation" danger confirmLabel="Delete"
          message={`Delete “${deleting.title}” and all of its messages? This cannot be undone.`}
          onConfirm={remove} onCancel={() => setDeleting(null)} />
      )}
    </aside>
  );
}
