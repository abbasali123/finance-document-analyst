export const money = (v: number, signed = false): string => {
  const s = Math.abs(v).toLocaleString("en-US", { style: "currency", currency: "USD" });
  return signed && v !== 0 ? (v < 0 ? "-" : "+") + s : s;
};

export const monthLabel = (m: string): string => {
  const [y, mo] = m.split("-").map(Number);
  return new Date(y, mo - 1, 1).toLocaleString("en-US", { month: "short", year: "numeric" });
};

export const pct = (v: number | null): string => (v === null ? "n/a" : `${v > 0 ? "+" : ""}${v.toFixed(1)}%`);

export type Route = { name: "dashboard" | "transactions" | "upload" | "ask" | "reports" };
export function parseRoute(hash: string): Route {
  const name = hash.replace(/^#\/?/, "").split("?")[0];
  return { name: (["transactions", "upload", "ask", "reports"].includes(name) ? name : "dashboard") as Route["name"] };
}

/** Stable palette per category so charts and chips agree. */
const PALETTE = ["#4f46e5", "#0ea5e9", "#10b981", "#f59e0b", "#ef4444", "#8b5cf6", "#ec4899", "#14b8a6", "#84cc16", "#f97316", "#6366f1", "#06b6d4", "#a3a3a3", "#64748b"];
export const CATEGORY_ORDER = ["Groceries", "Dining", "Transport", "Utilities", "Rent", "Shopping", "Entertainment", "Health", "Travel", "Subscriptions", "Income", "Transfers", "Fees", "Other"];
export const categoryColor = (c: string): string => PALETTE[Math.max(0, CATEGORY_ORDER.indexOf(c)) % PALETTE.length];
