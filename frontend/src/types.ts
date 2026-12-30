export interface Totals { spend: number; income: number; net: number; count: number }
export interface CategoryTotal { category: string; spend: number; share: number }
export interface MonthTotal { month: string; spend: number; income: number; net: number }
export interface MerchantTotal { merchant: string; spend: number; count: number }
export interface Summary {
  totals: Totals;
  by_category: CategoryTotal[];
  by_month: MonthTotal[];
  top_merchants: MerchantTotal[];
  anomalies: number;
  first_date: string | null;
  last_date: string | null;
}
export interface Transaction {
  id: number;
  document_id: number;
  date: string;
  description: string;
  merchant: string;
  amount: number;
  currency: string;
  category: string;
  category_source: string;
  is_anomaly: boolean;
  anomaly_reason: string | null;
}
export interface TransactionPage { total: number; items: Transaction[] }
export interface DocumentInfo {
  id: number;
  filename: string;
  kind: string;
  status: string;
  n_transactions: number;
  n_duplicates: number;
  warnings: string[];
  created_at: string;
}
export interface CategoryDelta { category: string; a: number; b: number; change: number; change_pct: number | null }
export interface Comparison {
  a: string; b: string; spend_a: number; spend_b: number; change: number; change_pct: number | null;
  categories: CategoryDelta[];
}
export interface MonthlyReport {
  month: string;
  totals: Totals;
  by_category: CategoryTotal[];
  top_merchants: MerchantTotal[];
  previous: Comparison | null;
  anomalies: Transaction[];
  narrative: string;
}
export interface Citation { document_id: number; filename: string; snippet: string; score: number }
export interface AskResult {
  question: string;
  intent: string;
  answer: string;
  columns: string[];
  rows: (string | number)[][];
  citations: Citation[];
}
export interface AppConfig { categories: string[]; currency: string; auth_required: boolean; max_upload_mb: number }
