/* The blank conversation: describe a complaint. */

import { useState, useSyncExternalStore } from "react";

import { Alert, DISCLAIMER, Loading } from "../components/ui.jsx";
import { CATEGORIES } from "../content.js";
import { START_TEXT } from "../context/auth.jsx";
import { UserMessage } from "./Message.jsx";
import { getState, submitComplaint, subscribe } from "./store.js";

const MIN_CHARS = 10;

/* Text carried over from the home page, or the unsent draft. */
function initialText() {
  const carried = sessionStorage.getItem(START_TEXT);
  if (carried) {
    sessionStorage.setItem("cg-draft", carried);
    sessionStorage.removeItem(START_TEXT);
  }
  return sessionStorage.getItem("cg-draft") || "";
}

function Form({ failure }) {
  const [text, setText] = useState(initialText);
  const [warning, setWarning] = useState("");
  const change = (value) => {
    setText(value);
    setWarning("");
    if (value) sessionStorage.setItem("cg-draft", value);
    else sessionStorage.removeItem("cg-draft");
  };
  const submit = (event) => {
    event.preventDefault();
    const complaint = text.trim();
    if (!complaint) setWarning("Please describe your complaint before submitting.");
    else if (complaint.length < MIN_CHARS) setWarning(`Please add more detail (at least ${MIN_CHARS} characters).`);
    else submitComplaint(complaint);
  };
  return (
    <div className="new-complaint">
      <h2>Describe your complaint</h2>
      <p className="muted">Say what you bought or booked, from whom, when, how much you paid, what went wrong and how the business responded.</p>
      {(warning || failure) && <Alert>{warning || failure}</Alert>}
      <form onSubmit={submit} noValidate>
        <div className="complaint-box">
          <label htmlFor="complaint">Your complaint</label>
          <textarea id="complaint" rows="7" maxLength="5000" value={text}
            placeholder={`Example: ${CATEGORIES[0][2]}`} onChange={(event) => change(event.target.value)} />
          <div className="complaint-box-foot">
            <span className="hint">{text.length} / 5000</span>
            <button type="submit" className="btn btn-primary">Analyse complaint</button>
          </div>
        </div>
      </form>
      <h3>Start from an example</h3>
      <div className="examples">
        {CATEGORIES.slice(0, 4).map(([title, description, example]) => (
          <button type="button" key={title} onClick={() => change(example)}>
            <b>{title}</b><span>{description}</span>
          </button>
        ))}
      </div>
      <p className="fine">{DISCLAIMER}</p>
    </div>
  );
}

export default function NewComplaint() {
  const { newRequest, newError } = useSyncExternalStore(subscribe, getState);
  return (
    <div className="chat-scroll">
      <div className="chat-content">
        {newRequest ? (
          <>
            <UserMessage text={newRequest.text} />
            <Loading>Searching the legal knowledge base and preparing your analysis…</Loading>
          </>
        ) : <Form failure={newError} />}
      </div>
    </div>
  );
}
