import type { Transaction } from "../types";
import { money } from "../utils";
import { AnomalyBadge, CategoryChip } from "./Common";

interface Props {
  items: Transaction[];
  categories?: string[];
  onCategory?: (id: number, category: string) => void;
}

export function TransactionTable({ items, categories, onCategory }: Props) {
  if (!items.length) return <p className="muted">No transactions match.</p>;
  return (
    <table className="tx">
      <thead>
        <tr><th>Date</th><th>Description</th><th>Category</th><th className="num">Amount</th></tr>
      </thead>
      <tbody>
        {items.map((t) => (
          <tr key={t.id} className={t.is_anomaly ? "flagged" : ""}>
            <td className="nowrap">{t.date}</td>
            <td>
              {t.description} {t.is_anomaly && <AnomalyBadge reason={t.anomaly_reason} />}
              {t.is_anomaly && t.anomaly_reason && <div className="reason">{t.anomaly_reason}</div>}
            </td>
            <td>
              {onCategory && categories ? (
                <select aria-label={`Category for ${t.description}`} value={t.category} onChange={(e) => onCategory(t.id, e.target.value)}>
                  {categories.map((c) => <option key={c}>{c}</option>)}
                </select>
              ) : (
                <CategoryChip name={t.category} />
              )}
              {t.category_source === "user" && <small className="muted"> edited</small>}
            </td>
            <td className={`num ${t.amount > 0 ? "pos" : ""}`}>{money(t.amount, true)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
