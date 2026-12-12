import { useState } from "react";
import { Upload } from "lucide-react";

import { api } from "../../api.js";
import { toast } from "../../components/toast.jsx";
import { Alert, ConfirmDialog, LoadState, Modal, useLoad } from "../../components/ui.jsx";
import { sourceKind } from "../../lib/format.js";

function UploadDialog({ onClose, onDone }) {
  const [problem, setProblem] = useState("");
  const [busy, setBusy] = useState(false);
  const submit = async (event) => {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    if (!data.get("file")?.name || !String(data.get("document_title")).trim()) {
      setProblem("Choose a file and enter its title.");
      return;
    }
    setBusy(true);
    setProblem("");
    const result = await api.adminUpload(data);
    setBusy(false);
    if (result.ok) onDone(`Indexed ${result.data.filename} as ${result.data.chunk_count} passages.`);
    else setProblem(result.error);
  };
  const field = (name, label, props) => (
    <div className="field">
      <label htmlFor={`upload-${name}`}>{label}</label>
      <input id={`upload-${name}`} name={name} {...props} />
    </div>
  );
  return (
    <Modal title="Upload a document" wide onClose={() => !busy && onClose()}>
      <p className="hint">PDF or UTF-8 text, up to 20 MB. Upload only verified official or clearly attributed material: the assistant will cite it.</p>
      {problem && <Alert>{problem}</Alert>}
      <form onSubmit={submit} noValidate>
        {field("file", "Document file", { type: "file", accept: ".pdf,.txt" })}
        {field("document_title", "Document title", { type: "text", maxLength: 300 })}
        {field("issuing_authority", "Issuing authority (optional)", { type: "text", maxLength: 300 })}
        <div className="grid two compact">
          {field("effective_date", "Effective date (optional)", { type: "date" })}
          {field("source_page", "Official source URL (optional)", { type: "url", maxLength: 500 })}
        </div>
        <div className="dialog-actions">
          <button type="button" className="btn" onClick={onClose} disabled={busy}>Cancel</button>
          <button type="submit" className="btn btn-primary" disabled={busy}>{busy ? "Indexing…" : "Upload and index"}</button>
        </div>
      </form>
    </Modal>
  );
}

export default function Documents() {
  const documents = useLoad(api.adminDocuments);
  const [term, setTerm] = useState("");
  const [uploading, setUploading] = useState(false);
  const [removing, setRemoving] = useState(null);
  const [busy, setBusy] = useState("");
  const [notice, setNotice] = useState("");

  const remove = async () => {
    const target = removing;
    setRemoving(null);
    setBusy(target.filename);
    const result = await api.adminRemove(target.filename);
    setBusy("");
    toast(result.ok ? `Removed ${target.filename} (${result.data.chunks_removed} passages).` : result.error);
    if (result.ok) {
      setNotice("");
      documents.reload();
    }
  };

  const needle = term.trim().toLowerCase();
  return (
    <section className="card">
      <div className="toolbar">
        <input type="search" className="grow" value={term} placeholder="Search documents" aria-label="Search documents"
          onChange={(event) => setTerm(event.target.value)} />
        <button type="button" className="btn btn-primary" onClick={() => setUploading(true)}>
          <Upload aria-hidden="true" /> Upload document
        </button>
      </div>
      {notice && <Alert kind="success">{notice}</Alert>}
      <LoadState source={documents}>
        {(list) => {
          const shown = list.filter((d) => !needle || `${d.document_title} ${d.filename}`.toLowerCase().includes(needle));
          return (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>{["Document", "Passages", "Type", "Effective", "Status", "Action"].map((h) => <th scope="col" key={h}>{h}</th>)}</tr>
                </thead>
                <tbody>
                  {shown.map((d) => (
                    <tr key={d.filename}>
                      <td><strong>{d.document_title || d.filename}</strong><span className="meta block">{d.filename}</span></td>
                      <td>{d.chunk_count}</td>
                      <td>{sourceKind(d.source_type)}</td>
                      <td className="nowrap">{d.effective_date || "—"}</td>
                      <td><span className={d.in_force ? "status ok" : "status wait"}>{d.in_force ? "In force" : "Not yet in force"}</span></td>
                      <td>
                        <button type="button" className="btn btn-small btn-danger" disabled={busy === d.filename}
                          aria-label={`Remove ${d.document_title || d.filename}`} onClick={() => setRemoving(d)}>
                          {busy === d.filename ? "Removing…" : "Remove"}
                        </button>
                      </td>
                    </tr>
                  ))}
                  {!shown.length && <tr><td colSpan="6">No documents match your search.</td></tr>}
                </tbody>
              </table>
            </div>
          );
        }}
      </LoadState>
      {uploading && (
        <UploadDialog onClose={() => setUploading(false)}
          onDone={(message) => { setUploading(false); setNotice(message); documents.reload(); }} />
      )}
      {removing && (
        <ConfirmDialog title="Remove document" danger confirmLabel="Remove"
          message={`Remove “${removing.document_title || removing.filename}” from the knowledge base? Its file is moved to data/removed/ and can be restored by hand.`}
          onConfirm={remove} onCancel={() => setRemoving(null)} />
      )}
    </section>
  );
}
