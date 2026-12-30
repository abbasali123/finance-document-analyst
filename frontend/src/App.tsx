import { useCallback, useEffect, useState } from "react";
import { api, getApiKey, setApiKey } from "./api";
import { Ask } from "./pages/Ask";
import { Dashboard } from "./pages/Dashboard";
import { Reports } from "./pages/Reports";
import { Transactions } from "./pages/Transactions";
import { Upload } from "./pages/Upload";
import type { AppConfig } from "./types";
import { parseRoute } from "./utils";

const NAV: [string, string, string][] = [
  ["dashboard", "#/", "Overview"],
  ["transactions", "#/transactions", "Transactions"],
  ["reports", "#/reports", "Reports"],
  ["ask", "#/ask", "Ask"],
  ["upload", "#/upload", "Documents"],
];

export default function App() {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash));
  const [config, setConfig] = useState<AppConfig | null>(null);
  const [needsKey, setNeedsKey] = useState(false);
  const [key, setKey] = useState(getApiKey());

  useEffect(() => {
    const on = () => setRoute(parseRoute(window.location.hash));
    window.addEventListener("hashchange", on);
    return () => window.removeEventListener("hashchange", on);
  }, []);

  const load = useCallback(() => {
    api.config().then((c) => { setConfig(c); setNeedsKey(false); }).catch((e: { status?: number }) => setNeedsKey(e.status === 401));
  }, []);
  useEffect(load, [load]);

  return (
    <div className="shell">
      <aside className="sidebar">
        <a className="brand" href="#/"><span className="logo">$</span> Finance Analyst</a>
        <nav aria-label="Main">
          {NAV.map(([name, href, label]) => (
            <a key={name} href={href} className={route.name === name ? "nav active" : "nav"}>{label}</a>
          ))}
        </nav>
        <details className="settings">
          <summary>Settings</summary>
          <label htmlFor="apikey">API key</label>
          <input id="apikey" type="password" value={key} placeholder={config?.auth_required ? "required" : "optional"} onChange={(e) => setKey(e.target.value)} />
          <button className="btn small" onClick={() => { setApiKey(key); load(); setRoute({ ...route }); }}>Save</button>
        </details>
      </aside>
      <main className="main" key={route.name}>
        {needsKey ? <p className="error">This server requires an API key. Enter it under Settings.</p> : (
          route.name === "transactions" ? <Transactions config={config} /> :
          route.name === "upload" ? <Upload /> :
          route.name === "ask" ? <Ask /> :
          route.name === "reports" ? <Reports /> : <Dashboard />
        )}
      </main>
    </div>
  );
}
