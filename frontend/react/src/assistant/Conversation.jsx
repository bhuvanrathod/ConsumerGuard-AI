/* A saved conversation: messages, follow-up suggestions and the message box. */

import { useEffect, useState, useSyncExternalStore } from "react";
import { ArrowUp } from "lucide-react";

import { toast } from "../components/toast.jsx";
import { Alert, DISCLAIMER, Loading } from "../components/ui.jsx";
import { AssistantMessage, UserMessage } from "./Message.jsx";
import { reveal } from "./scroll.js";
import { ask, getState, loadConversation, subscribe } from "./store.js";

const FOLLOW_UPS = [
  "Can I request a refund?",
  "Can the seller refuse a replacement?",
  "What documents should I keep?",
  "How do I approach the National Consumer Helpline?",
];

/* Enter sends; Shift+Enter starts a new line. */
function Composer({ id, disabled }) {
  const key = `cg-question-${id}`;
  const [text, setText] = useState(() => sessionStorage.getItem(key) || "");
  const change = (value) => {
    setText(value);
    sessionStorage.setItem(key, value);
  };
  const submit = (event) => {
    event.preventDefault();
    const question = text.trim();
    if (disabled) return;
    if (question.length < 2) {
      toast("Type your question first.");
      return;
    }
    change("");
    ask(id, question, "followup");
  };
  return (
    <form className="composer" onSubmit={submit}>
      <textarea rows="2" maxLength="2000" value={text} disabled={disabled} aria-label="Follow-up question"
        placeholder="Ask a follow-up question about this complaint"
        onChange={(event) => change(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            event.currentTarget.form.requestSubmit();
          }
        }} />
      <button type="submit" className="send-button" disabled={disabled} aria-label="Send" title="Send">
        <ArrowUp aria-hidden="true" />
      </button>
    </form>
  );
}

export default function Conversation({ id, onMissing }) {
  const { conversations, loadErrors, pending, errors, scroll } = useSyncExternalStore(subscribe, getState);
  const conversation = conversations[id];

  useEffect(() => {
    loadConversation(id).then((result) => { if (result.status === 404) onMissing(); });
  }, [id, onMissing]);

  useEffect(() => {
    if (!scroll || scroll.id !== id) return;
    const area = document.querySelector(".chat-content");
    if (!area) return;
    if (scroll.to === "answer") {
      const answers = area.querySelectorAll(".message-assistant");
      reveal(answers[answers.length - 1]);
    } else {
      reveal(area.querySelector(".chat-end"));
    }
  }, [scroll, id]);

  if (!conversation) {
    return (
      <div className="chat-scroll">
        <div className="chat-content">
          {loadErrors[id] ? (
            <>
              <Alert>{loadErrors[id]}</Alert>
              <button type="button" className="btn" onClick={() => loadConversation(id)}>Try again</button>
            </>
          ) : <Loading>Opening conversation…</Loading>}
        </div>
      </div>
    );
  }

  const { messages } = conversation;
  const first = messages.find((m) => m.role === "assistant");
  const last = messages[messages.length - 1];
  const unanswered = last?.role === "user";
  const sending = pending[id];
  const waiting = sending !== undefined;
  const error = errors[id];
  const retryText = unanswered ? last.content : !first ? conversation.original_complaint : "";
  const asked = new Set(messages.filter((m) => m.role === "user").map((m) => m.content));
  const suggestions = FOLLOW_UPS.filter((q) => !asked.has(q));

  return (
    <>
      <div className="chat-scroll">
        <div className="chat-content">
          {messages.map((message) => message.role === "user"
            ? <UserMessage key={message.id} text={message.content} />
            : <AssistantMessage key={message.id} message={message} first={message.id === first.id} />)}
          {waiting && (
            <>
              {!(unanswered && last.content === sending) && <UserMessage text={sending} />}
              <Loading>Retrieving relevant provisions and preparing a reply…</Loading>
            </>
          )}
          {!waiting && (
            <>
              {error && <Alert>{error}</Alert>}
              {retryText ? (
                <>
                  {unanswered && !error && <p className="muted">This message has not received a reply yet.</p>}
                  <button type="button" className="btn btn-primary"
                    onClick={() => ask(id, retryText, first ? "followup" : "analyse")}>
                    {unanswered ? "Generate response" : "Analyse this complaint"}
                  </button>
                </>
              ) : !first && <p className="muted">This conversation is empty. Start a new conversation to submit a complaint.</p>}
            </>
          )}
          {first && !waiting && !unanswered && suggestions.length > 0 && (
            <div className="follow-ups">
              <h2>Suggested follow-up questions</h2>
              <div>
                {suggestions.map((question) => (
                  <button type="button" key={question} onClick={() => ask(id, question, "followup")}>{question}</button>
                ))}
              </div>
            </div>
          )}
          <div className="chat-end" />
        </div>
      </div>
      {first && (
        <div className="chat-footer">
          <Composer key={id} id={id} disabled={waiting} />
          <p className="fine">{DISCLAIMER}</p>
        </div>
      )}
    </>
  );
}
