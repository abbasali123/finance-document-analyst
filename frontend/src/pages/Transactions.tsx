import { useState } from "react";
import { api } from "../api";
import { TransactionTable } from "../components/TransactionTable";
import { usePolling } from "../hooks/usePolling";
import type { AppConfig } from "../types";

export function Transactions({ config }: { config: AppConfig | null }) {
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [month, setMonth] = useState("");
  const [anomalies, setAnomalies] = useState(window.location.hash.includes("anomalies"));
  const { data, refresh } = usePolling(
    () => api.transactions({ q, category, month, anomalies, limit: 200 }),
    20000,
    [q, category, month, anomalies],
    false,
  );
  const { data: summary } = usePolling(() => api.summary(), 60000, [], false);
  return (
    <div className="stack">
      <h1>Transactions</h1>
      <div className="filters card">
        <input aria-label="Search" placeholder="Search description or merchant…" value={q} onChange={(e) => setQ(e.target.value)} />
        <select aria-label="Category filter" value={category} onChange={(e) => setCategory(e.target.value)}>
          <option value="">All categories</option>
          {(config?.categories ?? []).map((c) => <option key={c}>{c}</option>)}
        </select>
        <select aria-label="Month filter" value={month} onChange={(e) => setMonth(e.target.value)}>
          <option value="">All months</option>
          {(summary?.by_month ?? []).map((m) => <option key={m.month}>{m.month}</option>)}
        </select>
        <label className="check"><input type="checkbox" checked={anomalies} onChange={(e) => setAnomalies(e.target.checked)} /> Unusual only</label>
      </div>
      <p className="muted">{data ? `${data.total} transactions` : "Loading…"}</p>
      <div className="card">
        <TransactionTable
          items={data?.items ?? []}
          categories={config?.categories}
          onCategory={async (id, c) => { await api.setCategory(id, c); void refresh(); }}
        />
      </div>
    </div>
  );
}
