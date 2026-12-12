import { Link } from "react-router-dom";

import { api } from "../../api.js";
import { Alert, LoadState, useLoad } from "../../components/ui.jsx";

export default function Overview() {
  const stats = useLoad(api.adminStats);
  const documents = useLoad(api.adminDocuments);
  return (
    <>
      <LoadState source={stats}>
        {(data) => (
          <>
            <dl className="stats">
              {[["Registered users", data.total_users], ["Conversations", data.total_conversations],
                ["Messages", data.total_messages], ["Indexed passages", data.chroma_document_count]]
                .map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
            </dl>
            {!data.chroma_document_count && <Alert>The knowledge base is empty or unavailable. Check it under Maintenance.</Alert>}
            <p className="hint">Only totals are shown. Administrators cannot open users' conversations.</p>
          </>
        )}
      </LoadState>
      <div className="admin-columns">
        <section className="card">
          <div className="card-head">
            <h2>Passages by document</h2>
            <Link to="/admin/documents">Manage documents</Link>
          </div>
          <LoadState source={documents}>
            {(list) => {
              const largest = Math.max(1, ...list.map((d) => d.chunk_count));
              return (
                <ul className="bars">
                  {[...list].sort((a, b) => b.chunk_count - a.chunk_count).map((d) => (
                    <li key={d.filename}>
                      <span>{d.short_name || d.document_title || d.filename}</span>
                      <progress value={d.chunk_count} max={largest} aria-label={`${d.chunk_count} passages`} />
                      <b>{d.chunk_count}</b>
                    </li>
                  ))}
                </ul>
              );
            }}
          </LoadState>
        </section>
        <section className="card">
          <div className="card-head"><h2>Quick actions</h2></div>
          <div className="quick-actions">
            <Link className="btn btn-block" to="/admin/documents">Upload a document</Link>
            <Link className="btn btn-block" to="/admin/diagnostics">Test a search</Link>
            <Link className="btn btn-block" to="/admin/maintenance">Re-ingest the knowledge base</Link>
            <Link className="btn btn-block" to="/admin/users">View users</Link>
          </div>
        </section>
      </div>
    </>
  );
}
