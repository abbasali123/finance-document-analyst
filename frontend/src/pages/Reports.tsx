import { useState } from "react";
import { api } from "../api";
import { CategoryBars } from "../components/Charts";
import { Card, Kpi } from "../components/Common";
import { TransactionTable } from "../components/TransactionTable";
import { usePolling } from "../hooks/usePolling";
import { money, monthLabel, pct } from "../utils";

export function Reports() {
  const { data: summary } = usePolling(() => api.summary(), 60000, [], false);
  const months = (summary?.by_month ?? []).map((m) => m.month);
  const [picked, setPicked] = useState("");
  const month = picked || months[months.length - 1] || "";
  const { data: r, error } = usePolling(() => (month ? api.report(month) : Promise.resolve(null)), 60000, [month], false);

  async function download() {
    const md = await api.reportMarkdown(month);
    const url = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
    const a = document.createElement("a");
    a.href = url;
    a.download = `report-${month}.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  if (summary && !months.length) return <p className="muted">Upload documents to generate reports.</p>;
  return (
    <div className="stack">
      <div className="row between">
        <h1>Monthly report</h1>
        <div className="row">
          <select aria-label="Month" value={month} onChange={(e) => setPicked(e.target.value)}>
            {months.map((m) => <option key={m} value={m}>{monthLabel(m)}</option>)}
          </select>
          <button className="btn" disabled={!r} onClick={() => void download()}>Download .md</button>
        </div>
      </div>
      {error && <p className="error">{error}</p>}
      {r && (
        <>
          <p className="lead card">{r.narrative}</p>
          <div className="kpis">
            <Kpi label="Spending" value={money(r.totals.spend)} />
            <Kpi label="Income" value={money(r.totals.income)} tone="good" />
            <Kpi label="Net" value={money(r.totals.net, true)} tone={r.totals.net >= 0 ? "good" : "bad"} />
            {r.previous && (
              <Kpi label={`vs ${monthLabel(r.previous.a)}`} value={pct(r.previous.change_pct)} tone={r.previous.change > 0 ? "bad" : "good"} hint={`${money(r.previous.change, true)}`} />
            )}
          </div>
          <div className="two">
            <Card title="By category"><CategoryBars data={r.by_category} /></Card>
            {r.previous && (
              <Card title={`Biggest changes vs ${monthLabel(r.previous.a)}`}>
                <table className="tx mini">
                  <thead><tr><th>Category</th><th className="num">Before</th><th className="num">Now</th><th className="num">Change</th></tr></thead>
                  <tbody>
                    {r.previous.categories.slice(0, 6).map((c) => (
                      <tr key={c.category}>
                        <td>{c.category}</td><td className="num">{money(c.a)}</td><td className="num">{money(c.b)}</td>
                        <td className={`num ${c.change > 0 ? "neg" : "pos"}`}>{money(c.change, true)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Card>
            )}
          </div>
          {r.anomalies.length > 0 && <Card title="Unusual transactions"><TransactionTable items={r.anomalies} /></Card>}
        </>
      )}
    </div>
  );
}
