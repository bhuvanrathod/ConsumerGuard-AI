import { useState } from "react";

import { api } from "../../api.js";
import { Alert, Loading } from "../../components/ui.jsx";

export default function Diagnostics() {
  const [query, setQuery] = useState("");
  const [count, setCount] = useState("5");
  const [state, setState] = useState({});

  const submit = async (event) => {
    event.preventDefault();
    const text = query.trim();
    const k = Number(count);
    if (text.length < 3) return setState({ error: "Enter at least 3 characters." });
    if (!Number.isInteger(k) || k < 1 || k > 15) return setState({ error: "Choose between 1 and 15 passages." });
    setState({ running: true });
    const result = await api.adminDiagnostics(text, k);
    return setState(result.ok ? { items: result.data } : { error: result.error });
  };

  return (
    <>
      <section className="card">
        <p className="hint">Shows the passages retrieval returns for a query, without calling the AI. A lower distance means a closer match.</p>
        <form className="toolbar" onSubmit={submit} noValidate>
          <div className="field grow">
            <label htmlFor="diag-query">Query</label>
            <input id="diag-query" type="text" maxLength="5000" value={query} placeholder="e.g. refund for a defective product"
              onChange={(event) => setQuery(event.target.value)} />
          </div>
          <div className="field short">
            <label htmlFor="diag-count">Passages</label>
            <input id="diag-count" type="number" min="1" max="15" value={count} onChange={(event) => setCount(event.target.value)} />
          </div>
          <button type="submit" className="btn btn-primary" disabled={state.running}>{state.running ? "Searching…" : "Run retrieval"}</button>
        </form>
      </section>
      {state.running && <Loading>Searching…</Loading>}
      {state.error && <Alert>{state.error}</Alert>}
      {state.items?.length === 0 && <p>No passages were returned.</p>}
      {state.items?.map((item) => (
        <details className="diagnostic" key={item.rank}>
          <summary>
            {item.rank}. distance {item.distance.toFixed(3)} · {[item.source, item.page && `PDF page ${item.page}`,
              item.section && `section/rule ${item.section}`].filter(Boolean).join(" · ")}
          </summary>
          <pre className="output">{item.excerpt}</pre>
        </details>
      ))}
    </>
  );
}
