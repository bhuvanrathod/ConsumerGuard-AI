/* One message: the user's text, or an AI answer with its evidence. */

import { useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { Copy, Download } from "lucide-react";

import { toast } from "../components/toast.jsx";
import { Alert, DISCLAIMER } from "../components/ui.jsx";
import { draftKey, parseSources, plainDraft, splitSections } from "../lib/answer.js";
import { isWebAddress, plural, sourceKind } from "../lib/format.js";
import { downloadDraft, FORMATS } from "./download.js";
import { reveal } from "./scroll.js";

/* Raw HTML in an answer is never rendered, and images are dropped. */
export function Markdown({ children }) {
  return (
    <div className="prose">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        disallowedElements={["img"]}
        components={{ a: ({ node, ...props }) => <a {...props} target="_blank" rel="noopener noreferrer nofollow" /> }}
      >
        {children || ""}
      </ReactMarkdown>
    </div>
  );
}

export function UserMessage({ text }) {
  return (
    <article className="message message-user">
      <p className="speaker">You</p>
      <p className="user-text">{text}</p>
    </article>
  );
}

function DraftEditor({ body, messageId }) {
  const original = plainDraft(body);
  const [text, setText] = useState(() => sessionStorage.getItem(draftKey(messageId)) ?? original);
  const id = `draft-${messageId}`;
  const change = (value) => {
    setText(value);
    sessionStorage.setItem(draftKey(messageId), value);
  };
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      toast("Draft copied.");
    } catch {
      document.getElementById(id).select();
      toast("Press Ctrl+C to copy the selected draft.");
    }
  };
  return (
    <div className="draft">
      <label className="hint" htmlFor={id}>
        Replace the [square bracket] placeholders with your details. Your edits are included in the download.
      </label>
      <textarea id={id} className="draft-text" rows="16" maxLength="20000" value={text}
        onChange={(event) => change(event.target.value)} />
      <div className="download-row">
        <span className="download-label"><Download aria-hidden="true" /> Download draft:</span>
        {FORMATS.map(([label, format]) => (
          <button type="button" key={format} className="btn btn-small" onClick={() => downloadDraft(text, format)}>{label}</button>
        ))}
        <button type="button" className="btn btn-small btn-quiet" onClick={copy}><Copy aria-hidden="true" /> Copy</button>
      </div>
    </div>
  );
}

function Analysis({ message }) {
  const { preamble, sections } = splitSections(message.content);
  if (!sections.length) return <Markdown>{message.content}</Markdown>;
  const id = (index) => `section-${message.id}-${index}`;
  const listed = sections.filter((s) => s.key !== "important disclaimer");
  return (
    <>
      {listed.length > 3 && (
        <nav className="jump-list" aria-label="Sections of this analysis">
          {sections.map((s, index) => s.key !== "important disclaimer" && (
            <button type="button" key={id(index)} onClick={() => reveal(document.getElementById(id(index)))}>{s.title}</button>
          ))}
        </nav>
      )}
      {preamble && <Markdown>{preamble}</Markdown>}
      {sections.map(({ key, title, body }, index) => {
        if (key === "important disclaimer") {
          return <Alert kind="info" key={id(index)}>{body.replace(/\*/g, "").replace(/\s+/g, " ").trim() || DISCLAIMER}</Alert>;
        }
        const draft = key === "complaint draft";
        return (
          <section className={draft ? "answer-section draft-section" : "answer-section"} id={id(index)} key={id(index)}
            data-draft={draft ? "true" : undefined}>
            <h3>{title}</h3>
            {!body ? <p className="hint">The assistant returned nothing for this section.</p>
              : draft ? <DraftEditor body={body} messageId={message.id} />
                : <Markdown>{body}</Markdown>}
          </section>
        );
      })}
    </>
  );
}

function SourcePanel({ sources }) {
  if (!sources.length) return null;
  const passages = sources.reduce((total, s) => total + (s.passages || []).length, 0);
  return (
    <details className="sources">
      <summary>Sources: {plural(sources.length, "document")}{passages ? `, ${plural(passages, "passage")}` : ""}</summary>
      <p className="hint">
        Retrieved legal evidence: verbatim extracts from the knowledge base. The explanation outside this
        box is AI-generated. Section numbers are detected from the document text.
      </p>
      {sources.map((source) => (
        <section className="source" key={source.source}>
          <h4>{source.document_title || source.source} <span className="badge">{sourceKind(source.source_type)}</span></h4>
          <p className="meta">
            {[source.issuing_authority, source.gazette_reference,
              source.effective_date && `Effective ${source.effective_date}`].filter(Boolean).join(" · ")}
            {isWebAddress(source.source_page) && <> · <a href={source.source_page} target="_blank" rel="noopener noreferrer">Official source page</a></>}
          </p>
          {(source.passages || []).map((p) => (
            <div className="passage" key={p.ref}>
              <p className="passage-ref">
                {[p.ref && `Source ${p.ref}`, p.page && `PDF page ${p.page}`,
                  p.section && `${p.section_label || "Section"} ${p.section}`].filter(Boolean).join(" · ")}
              </p>
              <blockquote>{p.excerpt}</blockquote>
            </div>
          ))}
        </section>
      ))}
    </details>
  );
}

function GroundingNotices({ message }) {
  return (
    <>
      {message.context_quality === "none" && (
        <Alert kind="warning">No legal passages were retrieved for this answer, so treat it as general information only.</Alert>
      )}
      {message.context_quality === "weak" && (
        <Alert kind="warning">The knowledge base has no closely matching passage for this question. Check the sources before relying on the answer.</Alert>
      )}
      {message.unverified_references?.length > 0 && (
        <Alert kind="warning">
          Could not match these references to the retrieved passages: {message.unverified_references.join(", ")}. Verify them in the official text.
        </Alert>
      )}
    </>
  );
}

export function AssistantMessage({ message, first }) {
  return (
    <article className="message message-assistant">
      <p className="speaker">
        <img src="/assets/logo.svg" alt="" width="24" height="24" /> ConsumerGuard AI · generated explanation
      </p>
      <div className="answer">
        {first ? <Analysis message={message} /> : <Markdown>{message.content}</Markdown>}
        <GroundingNotices message={message} />
        <SourcePanel sources={parseSources(message.sources_json)} />
      </div>
    </article>
  );
}
