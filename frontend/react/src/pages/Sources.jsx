import { useState } from "react";
import { ExternalLink } from "lucide-react";

import { api } from "../api.js";
import { Alert, LoadState, PageBanner, useLoad, useTitle } from "../components/ui.jsx";
import { RIGHTS } from "../content.js";
import { isWebAddress, plural, sourceKind } from "../lib/format.js";

const FILTERS = [
  ["", "All"],
  ["official", "Official"],
  ["supplementary_txt", "Supplementary"],
  ["admin_upload", "Uploads"],
];
const matchesKind = (document, kind) =>
  !kind || (kind === "official"
    ? !["supplementary_txt", "admin_upload"].includes(document.source_type)
    : document.source_type === kind);

function Catalogue({ documents }) {
  const [term, setTerm] = useState("");
  const [kind, setKind] = useState("");
  const fields = ["document_title", "short_name", "issuing_authority", "filename", "gazette_reference"];
  const needle = term.trim().toLowerCase();
  const shown = documents.filter((d) =>
    matchesKind(d, kind) && (!needle || fields.some((f) => String(d[f] || "").toLowerCase().includes(needle))));
  return (
    <>
      <div className="toolbar">
        <div className="field grow">
          <label htmlFor="source-filter">Filter documents</label>
          <input id="source-filter" type="search" value={term} placeholder="Filter by title, authority or file name"
            onChange={(event) => setTerm(event.target.value)} />
        </div>
        <div className="segmented" role="group" aria-label="Document type">
          {FILTERS.filter(([value]) => !value || documents.some((d) => matchesKind(d, value))).map(([value, label]) => (
            <button type="button" key={label} aria-pressed={kind === value} onClick={() => setKind(value)}>{label}</button>
          ))}
        </div>
      </div>
      <p className="hint" role="status">{shown.length ? plural(shown.length, "document") : "No documents match that filter."}</p>
      <div className="grid two">
        {shown.map((d) => (
          <article className="document" key={d.filename}>
            <span className="badge">{sourceKind(d.source_type)}</span>
            <h3>{d.document_title || d.filename}</h3>
            <dl>
              {d.issuing_authority && <div><dt>Authority</dt><dd>{d.issuing_authority}</dd></div>}
              {d.gazette_reference && <div><dt>Reference</dt><dd>{d.gazette_reference}</dd></div>}
              {d.effective_date && <div><dt>Effective</dt><dd>{d.effective_date}</dd></div>}
              <div><dt>Indexed</dt><dd>{d.chunk_count} indexed passages</dd></div>
              <div><dt>File</dt><dd>{d.filename}</dd></div>
            </dl>
            {!d.in_force && <Alert kind="warning">Not yet in force. The assistant will not cite it before {d.effective_date}.</Alert>}
            {isWebAddress(d.source_page) && (
              <a className="document-link" href={d.source_page} target="_blank" rel="noopener noreferrer">
                Official source page <ExternalLink aria-hidden="true" />
              </a>
            )}
          </article>
        ))}
      </div>
    </>
  );
}

export default function Sources() {
  useTitle("Legal Sources");
  const catalogue = useLoad(api.sources);
  return (
    <>
      <PageBanner crumb="Legal Sources" title="Consumer rights and legal sources"
        lead="The assistant answers only from the documents listed on this page." />
      <section className="section">
        <div className="container">
          <h2>Your consumer rights</h2>
          <p className="hint">Summarised from Section 2(9), Consumer Protection Act, 2019. Read the official text for exact wording.</p>
          <dl className="rights grid three">
            {RIGHTS.map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}
          </dl>
        </div>
      </section>
      <section className="section section-tint">
        <div className="container">
          <h2>Document catalogue</h2>
          <LoadState source={catalogue}>{(documents) => <Catalogue documents={documents} />}</LoadState>
        </div>
      </section>
    </>
  );
}
