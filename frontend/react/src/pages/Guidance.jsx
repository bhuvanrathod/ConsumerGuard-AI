import { Link } from "react-router-dom";

import { Alert, DISCLAIMER, PageBanner, useTitle } from "../components/ui.jsx";
import { COMMISSIONS, EVIDENCE, HELPLINE_URL } from "../content.js";
import { useAuth } from "../context/auth.jsx";

const PARTS = [
  ["business", "Raise it with the business"],
  ["helpline", "Contact the helpline"],
  ["commission", "File before a Commission"],
  ["evidence", "Evidence to keep"],
  ["writing", "Writing the complaint"],
];

export default function Guidance() {
  useTitle("Complaint Guidance");
  const { user } = useAuth();
  const jump = (id) => document.getElementById(id).scrollIntoView({ behavior: "smooth" });
  return (
    <>
      <PageBanner crumb="Complaint Guidance" title="How to take up a consumer complaint"
        lead="General steps for resolving a consumer dispute in India." />
      <div className="container doc-layout">
        <nav className="on-page" aria-label="On this page">
          <h2>On this page</h2>
          {PARTS.map(([id, label]) => <button type="button" key={id} onClick={() => jump(id)}>{label}</button>)}
        </nav>
        <article className="doc">
          <section id="business">
            <h2>1. Raise it with the business</h2>
            <ul>
              <li>Write to the seller or service provider, state the facts and the remedy you want, and keep a copy.</li>
              <li>For online purchases, contact the platform's grievance officer. Under the E-Commerce Rules, 2020 the complaint is to be acknowledged within 48 hours and redressed within one month of receipt.</li>
            </ul>
          </section>
          <section id="helpline">
            <h2>2. Contact the National Consumer Helpline</h2>
            <p>Call <b>1915</b> or register at <a href={HELPLINE_URL} target="_blank" rel="noopener noreferrer">consumerhelpline.gov.in</a>. The helpline takes up grievances with businesses before any formal case.</p>
          </section>
          <section id="commission">
            <h2>3. File before a Consumer Commission</h2>
            <p>The commission depends on the value of the goods or services paid as consideration (Jurisdiction Rules, 2021).</p>
            <div className="table-wrap">
              <table>
                <thead><tr><th scope="col">Consideration paid</th><th scope="col">Commission</th></tr></thead>
                <tbody>{COMMISSIONS.map(([amount, name]) => <tr key={name}><td>{amount}</td><td>{name}</td></tr>)}</tbody>
              </table>
            </div>
            <p className="hint">The figures printed in the 2019 Act itself are different; the 2021 Rules revised them.</p>
            <ul>
              <li>A District Commission complaint may be filed where the opposite party resides or does business, where the cause of action arose, or where you reside or work (Section 34(2)).</li>
              <li>The Act allows electronic filing in the prescribed manner (Section 35).</li>
              <li>Complaints must ordinarily be filed within two years of the cause of action. A later complaint needs sufficient cause for the delay (Section 69).</li>
            </ul>
          </section>
          <section id="evidence">
            <h2>Evidence to keep</h2>
            {EVIDENCE.map(([title, text]) => <details className="faq" key={title}><summary>{title}</summary><p>{text}</p></details>)}
          </section>
          <section id="writing">
            <h2>Writing the complaint</h2>
            <ol>
              <li>Your name, address and contact details, and those of the opposite party.</li>
              <li>What you bought or availed, the date and the amount paid.</li>
              <li>What went wrong, in date order.</li>
              <li>What you already did and the replies you received.</li>
              <li>The relief you are asking for.</li>
              <li>A numbered list of attached documents, then your signature and date.</li>
            </ol>
            <Alert kind="info">Procedures and fees change. Confirm current requirements with the commission or the National Consumer Helpline. {DISCLAIMER}</Alert>
            <Link className="btn btn-primary" to={user ? "/assistant" : "/signup"}>Get an analysis of your complaint</Link>
          </section>
        </article>
      </div>
    </>
  );
}
