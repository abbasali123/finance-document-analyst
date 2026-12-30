import type { CategoryTotal, MonthTotal } from "../types";
import { categoryColor, money, monthLabel } from "../utils";

/** Grouped bars: spend vs income per month (hand-rolled SVG, no chart dependency). */
export function TrendChart({ data }: { data: MonthTotal[] }) {
  if (!data.length) return <p className="muted">No data yet.</p>;
  const W = 560, H = 220, pad = { l: 52, r: 12, t: 12, b: 28 };
  const max = Math.max(...data.flatMap((d) => [d.spend, d.income]), 1);
  const nice = Math.ceil(max / 1000) * 1000;
  const iw = W - pad.l - pad.r, ih = H - pad.t - pad.b;
  const band = iw / data.length;
  const bw = Math.min(34, band / 3);
  const y = (v: number) => pad.t + ih - (v / nice) * ih;
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((t) => t * nice);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label="Monthly income and spending" className="chart">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={pad.l} x2={W - pad.r} y1={y(t)} y2={y(t)} stroke="#e3e6ee" />
          <text x={pad.l - 8} y={y(t) + 4} textAnchor="end" className="axis">{t >= 1000 ? `${t / 1000}k` : t}</text>
        </g>
      ))}
      {data.map((d, i) => {
        const cx = pad.l + band * i + band / 2;
        return (
          <g key={d.month}>
            <rect x={cx - bw - 2} y={y(d.income)} width={bw} height={y(0) - y(d.income)} rx={3} fill="#10b981">
              <title>{`Income ${money(d.income)}`}</title>
            </rect>
            <rect x={cx + 2} y={y(d.spend)} width={bw} height={y(0) - y(d.spend)} rx={3} fill="#4f46e5">
              <title>{`Spend ${money(d.spend)}`}</title>
            </rect>
            <text x={cx} y={H - 8} textAnchor="middle" className="axis">{monthLabel(d.month)}</text>
          </g>
        );
      })}
    </svg>
  );
}

export function Legend() {
  return (
    <div className="legend">
      <span><i style={{ background: "#10b981" }} /> Income</span>
      <span><i style={{ background: "#4f46e5" }} /> Spending</span>
    </div>
  );
}

/** Horizontal share bars per category. */
export function CategoryBars({ data }: { data: CategoryTotal[] }) {
  if (!data.length) return <p className="muted">No spending yet.</p>;
  const max = Math.max(...data.map((d) => d.spend), 1);
  return (
    <ul className="catbars" aria-label="Spending by category">
      {data.map((c) => (
        <li key={c.category}>
          <span className="cat-name"><i style={{ background: categoryColor(c.category) }} />{c.category}</span>
          <span className="bar"><span style={{ width: `${(c.spend / max) * 100}%`, background: categoryColor(c.category) }} /></span>
          <span className="cat-val">{money(c.spend)} <small>{(c.share * 100).toFixed(0)}%</small></span>
        </li>
      ))}
    </ul>
  );
}
