import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import type { AskResult } from "../types";

const SUGGESTIONS = [
  "How much did I spend in March?",
  "What are my top merchants?",
  "How much did I spend on dining in February?",
  "Show spending by month",
  "What does the dental invoice say about payment terms?",
];

type Turn = { q: string; a?: AskResult; error?: string };

export function Ask() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const end = useRef<HTMLDivElement>(null);
  useEffect(() => {
    end.current?.scrollIntoView?.({ block: "end" });
  }, [turns]);

  async function ask(q: string) {
    if (q.trim().length < 3 || busy) return;
    setBusy(true);
    setText("");
    setTurns((t) => [...t, { q }]);
    try {
      const a = await api.ask(q);
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, a } : x)));
    } catch (e) {
      setTurns((t) => t.map((x, i) => (i === t.length - 1 ? { ...x, error: e instanceof Error ? e.message : String(e) } : x)));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="stack ask">
      <h1>Ask about your spending</h1>
      <p className="muted">Questions are turned into a safe structured query; the numbers always come from your transactions.</p>
      <div className="thread">
        {!turns.length && (
          <div className="suggestions">
            {SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => void ask(s)}>{s}</button>)}
          </div>
        )}
        {turns.map((t, i) => (
          <div key={i} className="turn">
            <div className="bubble user">{t.q}</div>
            <div className="bubble bot">
              {t.error ? <span className="error">{t.error}</span> : t.a ? <Answer a={t.a} /> : <span className="muted">Thinking…</span>}
            </div>
          </div>
        ))}
        <div ref={end} />
      </div>
      <form className="composer" onSubmit={(e) => { e.preventDefault(); void ask(text); }}>
        <input aria-label="Question" value={text} placeholder="e.g. How much did I spend on groceries in January?" onChange={(e) => setText(e.target.value)} />
        <button className="btn primary" disabled={busy || text.trim().length < 3}>Ask</button>
      </form>
    </div>
  );
}

function Answer({ a }: { a: AskResult }) {
  const multi = a.rows.length > 0 && !(a.columns.length === 1);
  return (
    <>
      <p>{a.answer}</p>
      {multi && (
        <table className="tx mini">
          <thead><tr>{a.columns.map((c) => <th key={c}>{c}</th>)}</tr></thead>
          <tbody>
            {a.rows.slice(0, 8).map((r, i) => (
              <tr key={i}>{r.map((v, j) => <td key={j} className={typeof v === "number" ? "num" : ""}>{typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 2 }) : v}</td>)}</tr>
            ))}
          </tbody>
        </table>
      )}
      {a.citations.length > 0 && (
        <div className="cites">
          <small className="muted">Sources</small>
          {a.citations.slice(0, 2).map((c, i) => <div key={i} className="cite"><strong>{c.filename}</strong><span>{c.snippet}</span></div>)}
        </div>
      )}
    </>
  );
}
