import type { ReactNode } from "react";
import { categoryColor } from "../utils";

export function Kpi({ label, value, tone, hint }: { label: string; value: string; tone?: "good" | "bad"; hint?: string }) {
  return (
    <div className="card kpi">
      <span className="muted">{label}</span>
      <strong className={tone}>{value}</strong>
      {hint && <small className="muted">{hint}</small>}
    </div>
  );
}

export const CategoryChip = ({ name }: { name: string }) => (
  <span className="chip-cat"><i style={{ background: categoryColor(name) }} />{name}</span>
);

export const Card = ({ title, children, action }: { title: string; children: ReactNode; action?: ReactNode }) => (
  <section className="card panel">
    <header><h3>{title}</h3>{action}</header>
    {children}
  </section>
);

export const AnomalyBadge = ({ reason }: { reason: string | null }) => (
  <span className="badge warn" title={reason ?? ""}>Unusual</span>
);
