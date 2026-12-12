import { useState } from "react";

import { api } from "../../api.js";
import { Alert, ConfirmDialog, Loading } from "../../components/ui.jsx";

function Task({ title, text, label, confirm, call, success }) {
  const [asking, setAsking] = useState(false);
  const [state, setState] = useState({});
  const run = async () => {
    setAsking(false);
    setState({ running: true });
    const result = await call();
    setState(result.ok ? { data: result.data } : { error: result.error });
  };
  return (
    <section className="card">
      <h2>{title}</h2>
      <p>{text}</p>
      <button type="button" className="btn btn-primary" disabled={state.running} onClick={() => setAsking(true)}>
        {state.running ? "Working…" : label}
      </button>
      {state.running && <Loading>Working… this can take several minutes. Keep this page open.</Loading>}
      {state.error && <Alert>{state.error}</Alert>}
      {state.data && (
        <>
          {state.data.status === "success"
            ? <Alert kind="success">{success(state.data)}</Alert>
            : <Alert kind="warning">Finished with errors. Review the output below.</Alert>}
          <pre className="output">{state.data.output}</pre>
        </>
      )}
      {asking && <ConfirmDialog title={title} message={confirm} confirmLabel={label} onConfirm={run} onCancel={() => setAsking(false)} />}
    </section>
  );
}

export default function Maintenance() {
  return (
    <>
      <Task
        title="Re-ingest the knowledge base"
        text="Rebuilds the search index from every file in data/raw/. The current index is backed up first. The assistant cannot search while this runs."
        label="Re-ingest documents"
        confirm="Rebuild the search index now? The current index is backed up first."
        call={api.adminReingest}
        success={(data) => `Re-ingestion complete. Backup: data/${data.backup}`}
      />
      <Task
        title="Download official source documents"
        text="Downloads the approved documents listed in data/source_manifest.json. Internet access is required. Re-ingest afterwards to index changes."
        label="Download sources"
        confirm="Download or refresh the official source documents?"
        call={api.adminFetch}
        success={() => "Download finished."}
      />
    </>
  );
}
