import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import App from "./App";
import { CategoryBars, TrendChart } from "./components/Charts";
import { TransactionTable } from "./components/TransactionTable";
import { money, monthLabel, parseRoute, pct } from "./utils";

const summary = {
  totals: { spend: 1200, income: 3000, net: 1800, count: 12 },
  by_category: [{ category: "Rent", spend: 1000, share: 0.83 }, { category: "Dining", spend: 200, share: 0.17 }],
  by_month: [{ month: "2025-01", spend: 600, income: 1500, net: 900 }, { month: "2025-02", spend: 600, income: 1500, net: 900 }],
  top_merchants: [{ merchant: "Landlord", spend: 1000, count: 2 }],
  anomalies: 1, first_date: "2025-01-01", last_date: "2025-02-28",
};
const tx = (o = {}) => ({
  id: 1, document_id: 1, date: "2025-01-02", description: "LUXURY WATCH", merchant: "Luxury", amount: -1899,
  currency: "USD", category: "Shopping", category_source: "rule", is_anomaly: true,
  anomaly_reason: "47x the typical Shopping charge", ...o,
});

describe("utils", () => {
  it("formats", () => {
    expect(money(-1234.5, true)).toBe("-$1,234.50");
    expect(monthLabel("2025-03")).toMatch(/Mar/);
    expect(pct(12.34)).toBe("+12.3%");
    expect(pct(null)).toBe("n/a");
    expect(parseRoute("#/ask").name).toBe("ask");
    expect(parseRoute("#/nope").name).toBe("dashboard");
  });
});

describe("components", () => {
  it("renders charts with accessible labels", () => {
    render(<><TrendChart data={summary.by_month} /><CategoryBars data={summary.by_category} /></>);
    expect(screen.getByRole("img", { name: /Monthly income and spending/ })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: /by category/ })).toHaveTextContent("Rent");
  });

  it("flags unusual transactions and lets the user recategorise", async () => {
    const onCategory = vi.fn();
    render(<TransactionTable items={[tx()]} categories={["Shopping", "Entertainment"]} onCategory={onCategory} />);
    expect(screen.getByText("Unusual")).toBeInTheDocument();
    expect(screen.getByText(/47x the typical/)).toBeInTheDocument();
    await userEvent.selectOptions(screen.getByLabelText(/Category for LUXURY WATCH/), "Entertainment");
    expect(onCategory).toHaveBeenCalledWith(1, "Entertainment");
  });
});

describe("App", () => {
  beforeEach(() => {
    window.location.hash = "";
    vi.stubGlobal("fetch", vi.fn(async (url: string) => {
      let body: unknown = {};
      if (url.includes("/config")) body = { categories: ["Rent", "Dining"], currency: "USD", auth_required: false, max_upload_mb: 10 };
      else if (url.includes("/summary")) body = summary;
      else if (url.includes("/transactions")) body = { total: 1, items: [tx()] };
      return new Response(JSON.stringify(body), { status: 200 });
    }));
  });
  afterEach(() => vi.unstubAllGlobals());

  it("shows the overview with KPIs", async () => {
    render(<App />);
    expect(await screen.findByText("$3,000.00")).toBeInTheDocument();
    expect(screen.getByText("Total spending")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ask" })).toBeInTheDocument();
  });

  it("answers a question on the Ask page", async () => {
    window.location.hash = "#/ask";
    (fetch as unknown as ReturnType<typeof vi.fn>).mockImplementation(async (url: string, init?: RequestInit) => {
      if (url.includes("/ask")) {
        expect(JSON.parse(String(init?.body)).question).toMatch(/March/);
        return new Response(JSON.stringify({ question: "q", intent: "analytics", answer: "You spent $5,435.79.", columns: ["total_spend"], rows: [[5435.79]], citations: [] }), { status: 200 });
      }
      return new Response(JSON.stringify({ categories: [], auth_required: false }), { status: 200 });
    });
    render(<App />);
    await userEvent.type(screen.getByLabelText("Question"), "How much did I spend in March?");
    await userEvent.click(screen.getByRole("button", { name: "Ask" }));
    expect(await screen.findByText("You spent $5,435.79.")).toBeInTheDocument();
  });
});
