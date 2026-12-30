import { api } from "../api";
import { CategoryBars, Legend, TrendChart } from "../components/Charts";
import { Card, Kpi } from "../components/Common";
import { TransactionTable } from "../components/TransactionTable";
import { usePolling } from "../hooks/usePolling";
import { money, monthLabel } from "../utils";

export function Dashboard() {
  const { data: s, error } = usePolling(() => api.summary(), 15000, [], false);
  const { data: flagged } = usePolling(() => api.transactions({ anomalies: true, limit: 6 }), 15000, [], false);
  if (error) return <p className="error">{error}</p>;
  if (!s) return <p className="muted">Loading…</p>;
  if (!s.totals.count)
    return (
      <div className="empty card">
        <h2>No data yet</h2>
        <p className="muted">Upload a bank statement CSV, a PDF statement or an invoice to get started.</p>
        <a className="btn primary" href="#/upload">Upload documents</a>
      </div>
    );
  const months = s.by_month;
  const last = months[months.length - 1];
  const avg = months.length ? months.reduce((a, m) => a + m.spend, 0) / months.length : 0;
  return (
    <div className="stack">
      <h1>Overview</h1>
      <p className="muted">{s.first_date} to {s.last_date} · {s.totals.count} transactions</p>
      <div className="kpis">
        <Kpi label="Total spending" value={money(s.totals.spend)} hint={`avg ${money(avg)} / month`} />
        <Kpi label="Total income" value={money(s.totals.income)} tone="good" />
        <Kpi label="Net cash flow" value={money(s.totals.net, true)} tone={s.totals.net >= 0 ? "good" : "bad"} />
        <Kpi label="Unusual transactions" value={String(s.anomalies)} hint={last ? `latest month ${monthLabel(last.month)}` : undefined} />
      </div>
      <div className="two">
        <Card title="Income vs spending by month" action={<Legend />}><TrendChart data={months} /></Card>
        <Card title="Spending by category"><CategoryBars data={s.by_category} /></Card>
      </div>
      <div className="two">
        <Card title="Top merchants">
          <ol className="merchants">
            {s.top_merchants.map((m) => (
              <li key={m.merchant}><span>{m.merchant} <small className="muted">{m.count}×</small></span><strong>{money(m.spend)}</strong></li>
            ))}
          </ol>
        </Card>
        <Card title="Needs a look" action={<a href="#/transactions?anomalies">View all</a>}>
          <TransactionTable items={flagged?.items ?? []} />
        </Card>
      </div>
    </div>
  );
}
