import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight } from "lucide-react";

import { startNew } from "../assistant/store.js";
import { DISCLAIMER, useTitle } from "../components/ui.jsx";
import { CATEGORIES, FAQ, HELPLINE_URL, RIGHTS, STEPS } from "../content.js";
import { START_TEXT, useAuth } from "../context/auth.jsx";

/* Opens the assistant with some text ready, going through sign-up if needed. */
function useStartComplaint() {
  const { user } = useAuth();
  const navigate = useNavigate();
  return (text) => {
    if (text) sessionStorage.setItem(START_TEXT, text.slice(0, 5000));
    startNew();
    navigate(user ? "/assistant" : "/signup");
  };
}

function Hero() {
  const { user } = useAuth();
  const start = useStartComplaint();
  const [text, setText] = useState("");
  return (
    <section className="hero">
      <div className="container hero-grid">
        <div>
          <p className="eyebrow">Consumer protection assistance for India</p>
          <h1>Understand your consumer rights before you file a complaint</h1>
          <p className="lead">
            Describe a dispute in plain language. ConsumerGuard AI searches Indian consumer
            protection documents, explains your options and shows what it relied on.
          </p>
          <div className="actions">
            <Link className="btn btn-primary btn-large" to={user ? "/assistant" : "/signup"}>
              {user ? "Open the assistant" : "Create a free account"}
            </Link>
            <Link className="btn btn-large btn-on-dark" to="/sources">View legal sources</Link>
          </div>
        </div>
        <form className="quick-start" onSubmit={(event) => { event.preventDefault(); start(text.trim()); }}>
          <h2>Start with your problem</h2>
          <label htmlFor="quick-text">What happened?</label>
          <textarea id="quick-text" rows="6" maxLength="5000" value={text}
            placeholder="Example: I bought a refrigerator online and it stopped cooling after three weeks…"
            onChange={(event) => setText(event.target.value)} />
          <button type="submit" className="btn btn-primary btn-large btn-block">
            Get started <ArrowRight aria-hidden="true" />
          </button>
          <p className="fine">
            {user ? "You can edit the text before it is analysed." : "You will create an account first. Your text is kept."}
          </p>
        </form>
      </div>
    </section>
  );
}

export default function Home() {
  useTitle("Home");
  const start = useStartComplaint();
  return (
    <>
      <Hero />

      <section className="section">
        <div className="container">
          <div className="section-head">
            <p className="eyebrow">Common problems</p>
            <h2>What do you need help with?</h2>
            <p>Choose a situation to start from an example you can edit.</p>
          </div>
          <div className="grid three">
            {CATEGORIES.map(([title, description, example]) => (
              <button type="button" className="topic" key={title} onClick={() => start(example)}>
                <span className="topic-title">{title}</span>
                <span className="topic-text">{description}</span>
                <span className="topic-link">Start from this example <ArrowRight aria-hidden="true" /></span>
              </button>
            ))}
          </div>
        </div>
      </section>

      <section className="section section-tint">
        <div className="container">
          <div className="section-head">
            <p className="eyebrow">Process</p>
            <h2>How it works</h2>
          </div>
          <ol className="grid four steps">
            {STEPS.map(([title, text]) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
          </ol>
        </div>
      </section>

      <section className="section">
        <div className="container split">
          <div className="section-head left">
            <p className="eyebrow">Consumer Protection Act, 2019</p>
            <h2>Your six consumer rights</h2>
            <p>Summarised from Section 2(9). Read the official text for exact wording.</p>
            <Link className="btn" to="/sources">Read more and view sources</Link>
          </div>
          <dl className="rights">
            {RIGHTS.map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}
          </dl>
        </div>
      </section>

      <section className="section section-tint">
        <div className="container narrow">
          <div className="section-head">
            <p className="eyebrow">Questions</p>
            <h2>Frequently asked questions</h2>
          </div>
          {FAQ.map(([question, answer]) => (
            <details className="faq" key={question}><summary>{question}</summary><p>{answer}</p></details>
          ))}
        </div>
      </section>

      <section className="call-to-action">
        <div className="container call-row">
          <div>
            <h2>Need help right now?</h2>
            <p>The National Consumer Helpline takes up grievances before any formal case. Call 1915.</p>
          </div>
          <div className="actions">
            <a className="btn btn-light" href={HELPLINE_URL} target="_blank" rel="noopener noreferrer">Visit the helpline website</a>
            <Link className="btn btn-on-dark" to="/guidance">Read filing guidance</Link>
          </div>
        </div>
      </section>
      <p className="container fine home-disclaimer">{DISCLAIMER}</p>
    </>
  );
}
