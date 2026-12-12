import { Link } from "react-router-dom";

import { Alert, DISCLAIMER, PageBanner, useTitle } from "../components/ui.jsx";
import { useAuth } from "../context/auth.jsx";

const PROCESS = [
  ["Search", "Your description is converted into an embedding (all-MiniLM-L6-v2) and matched against passages stored in ChromaDB. Documents not yet in force are excluded."],
  ["Assemble", "The closest passages are placed in a prompt that tells the model to rely only on them and to mark which source supports each statement."],
  ["Explain", "Google's Gemini model writes the explanation. The retrieved passages are shown with it, and section references that cannot be matched to them are flagged."],
  ["Save", "The conversation and its sources are stored in a local SQLite database under your account."],
];

export default function About() {
  useTitle("About");
  const { user } = useAuth();
  return (
    <>
      <PageBanner crumb="About" title="About ConsumerGuard AI"
        lead="An assistant that helps people understand Indian consumer protection law and prepare a complaint." />
      <section className="section">
        <div className="container split">
          <div className="section-head left">
            <p className="eyebrow">Our purpose</p>
            <h2>Plain answers that you can check</h2>
            <p>Consumer law is public, but it is long and hard to search. ConsumerGuard AI finds passages that may apply to your problem, explains them in everyday language and shows the original text beside the explanation.</p>
            <Link className="btn btn-primary" to={user ? "/assistant" : "/signup"}>Try the assistant</Link>
          </div>
          <ol className="timeline">
            {PROCESS.map(([title, text]) => <li key={title}><h3>{title}</h3><p>{text}</p></li>)}
          </ol>
        </div>
      </section>
      <section className="section section-tint">
        <div className="container narrow">
          <h2>Limits you should know</h2>
          <ul>
            <li>The knowledge base is a small set of documents; it does not cover every law, amendment, state rule or court decision.</li>
            <li>AI explanations can be incomplete or wrong. Check them against the sources.</li>
            <li>Your complaint text and recent conversation are sent to Google's Gemini API to generate answers. Leave out ID numbers, bank details and other sensitive data.</li>
            <li>The assistant does not file complaints for you.</li>
          </ul>
          <Alert kind="info">{DISCLAIMER}</Alert>
        </div>
      </section>
    </>
  );
}
