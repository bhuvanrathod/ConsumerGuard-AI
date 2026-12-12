/* AI Complaint Assistant: history on the left, conversation on the right. */

import { useCallback, useEffect, useState, useSyncExternalStore } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ChevronDown, PanelLeft, Plus } from "lucide-react";

import { toast } from "../components/toast.jsx";
import { Dropdown, useTitle } from "../components/ui.jsx";
import { draftKey, findDraft } from "../lib/answer.js";
import Conversation from "./Conversation.jsx";
import { downloadDraft, FORMATS } from "./download.js";
import History from "./History.jsx";
import NewComplaint from "./NewComplaint.jsx";
import { reveal } from "./scroll.js";
import { getState, refreshHistory, registerView, setActive, startNew, subscribe } from "./store.js";

const WIDE = "(min-width: 901px)";

function useWideScreen() {
  const [wide, setWide] = useState(() => window.matchMedia(WIDE).matches);
  useEffect(() => {
    const query = window.matchMedia(WIDE);
    const update = () => setWide(query.matches);
    query.addEventListener("change", update);
    return () => query.removeEventListener("change", update);
  }, []);
  return wide;
}

export default function AssistantPage() {
  useTitle("AI Complaint Assistant");
  const [query] = useSearchParams();
  const navigate = useNavigate();
  const raw = query.get("c") || "";
  const activeId = /^\d+$/.test(raw) ? Number(raw) : null;
  const { conversations } = useSyncExternalStore(subscribe, getState);
  const conversation = activeId ? conversations[activeId] : null;
  const draft = conversation ? findDraft(conversation.messages) : null;

  const wide = useWideScreen();
  const [hidden, setHidden] = useState(() => localStorage.getItem("cg-history") === "hidden");
  const [drawer, setDrawer] = useState(false);
  const shown = wide ? !hidden : drawer;

  useEffect(() => setActive(activeId), [activeId]);
  useEffect(() => setDrawer(false), [activeId]);
  useEffect(
    () => registerView({ activeId, open: (id) => navigate(`/assistant?c=${id}`) }),
    [activeId, navigate],
  );
  useEffect(() => {
    const escape = (event) => { if (event.key === "Escape") setDrawer(false); };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, []);

  const missing = useCallback(() => {
    setActive(null);
    toast("That conversation was not found.");
    navigate("/assistant", { replace: true });
  }, [navigate]);

  const newConversation = () => {
    startNew();
    refreshHistory();
    setDrawer(false);
    navigate("/assistant");
    window.scrollTo(0, 0);
  };

  const toggle = () => {
    if (!wide) setDrawer(!drawer);
    else {
      localStorage.setItem("cg-history", hidden ? "shown" : "hidden");
      setHidden(!hidden);
    }
  };

  const draftText = () => sessionStorage.getItem(draftKey(draft.messageId)) ?? draft.original;

  return (
    <div className={`assistant${hidden ? " history-hidden" : ""}${drawer ? " drawer-open" : ""}`}>
      <History activeId={activeId} onNew={newConversation} onClose={() => setDrawer(false)} />
      <div className="drawer-backdrop" onClick={() => setDrawer(false)} />
      <div className="chat">
        <div className="chat-bar">
          <button type="button" className="btn history-toggle" aria-expanded={shown} onClick={toggle}>
            <PanelLeft aria-hidden="true" />
            <span>{wide ? (shown ? "Hide history" : "Show history") : "History"}</span>
          </button>
          <h1 className="chat-title">{conversation?.title || "AI Complaint Assistant"}</h1>
          <div className="chat-bar-actions">
            {draft && (
              <>
                <button type="button" className="btn draft-jump" onClick={() => reveal(document.querySelector("[data-draft]"))}>
                  Complaint draft
                </button>
                <Dropdown className="btn btn-primary" panelClass="download-menu"
                  trigger={<>Download <ChevronDown aria-hidden="true" /></>}>
                  {(close) => FORMATS.map(([label, format]) => (
                    <button type="button" key={format} onClick={() => { close(); downloadDraft(draftText(), format); }}>
                      Download as {label}
                    </button>
                  ))}
                </Dropdown>
              </>
            )}
            <button type="button" className="btn new-in-bar" onClick={newConversation}>
              <Plus aria-hidden="true" /> New conversation
            </button>
          </div>
        </div>
        {activeId
          ? <Conversation key={activeId} id={activeId} onMissing={missing} />
          : <NewComplaint />}
      </div>
    </div>
  );
}
