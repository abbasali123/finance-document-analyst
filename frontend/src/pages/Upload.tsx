import { useRef, useState } from "react";
import { api } from "../api";
import { usePolling } from "../hooks/usePolling";

export function Upload() {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const { data: docs, refresh } = usePolling(() => api.documents(), 30000, [], false);

  async function send(files: FileList | null) {
    if (!files?.length) return;
    setBusy(true);
    setMsg(null);
    const lines: string[] = [];
    let ok = true;
    for (const f of Array.from(files)) {
      try {
        const d = await api.upload(f);
        lines.push(`${d.filename}: ${d.n_transactions} transactions imported${d.n_duplicates ? `, ${d.n_duplicates} duplicates skipped` : ""}`);
      } catch (e) {
        ok = false;
        lines.push(`${f.name}: ${e instanceof Error ? e.message : String(e)}`);
      }
    }
    setMsg({ ok, text: lines.join("\n") });
    setBusy(false);
    if (input.current) input.current.value = "";
    void refresh();
  }

  return (
    <div className="stack">
      <h1>Documents</h1>
      <label
        className="dropzone card"
        onDragOver={(e) => e.preventDefault()}
        onDrop={(e) => { e.preventDefault(); void send(e.dataTransfer.files); }}
      >
        <strong>{busy ? "Processing…" : "Drop statements or invoices here, or click to choose"}</strong>
        <span className="muted">CSV bank exports, PDF statements, invoices and receipts (PDF or TXT)</span>
        <input ref={input} type="file" accept=".csv,.pdf,.txt" multiple hidden onChange={(e) => void send(e.target.files)} />
      </label>
      {msg && <pre className={msg.ok ? "notice good" : "notice bad"}>{msg.text}</pre>}
      <div className="card">
        <table className="tx">
          <thead><tr><th>File</th><th>Type</th><th className="num">Transactions</th><th>Notes</th><th /></tr></thead>
          <tbody>
            {(docs ?? []).map((d) => (
              <tr key={d.id}>
                <td>{d.filename}</td>
                <td><span className="badge info">{d.kind}</span></td>
                <td className="num">{d.n_transactions}</td>
                <td className="muted">{d.warnings.join(" ") || "—"}</td>
                <td><button className="btn small danger" onClick={async () => { await api.deleteDocument(d.id); void refresh(); }}>Remove</button></td>
              </tr>
            ))}
            {docs && !docs.length && <tr><td colSpan={5} className="muted">Nothing uploaded yet.</td></tr>}
          </tbody>
        </table>
      </div>
    </div>
  );
}
