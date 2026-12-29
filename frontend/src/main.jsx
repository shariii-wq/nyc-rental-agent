import React, { useState } from "react";
import { createRoot } from "react-dom/client";

const EXAMPLES = ["Compare median price by room type", "Median availability by borough",
  "Price distribution in Manhattan", "How many private rooms are in Brooklyn?"];
const fmt = v => v === null ? "-" : typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 2 }) : v;

function Chart({ chart }) {
  const max = Math.max(...chart.data.map(d => d.value), 1);
  return <section className="card"><h2>{chart.title}</h2>
    {chart.data.map(d => <div className="row" key={d.label}>
      <span className="name">{d.label}</span>
      <span className="track"><span className="bar" style={{ width: `${(d.value / max) * 100}%` }} /></span>
      <span className="val">{fmt(d.value)}</span></div>)}
    <small>Unit: {chart.unit}</small></section>;
}

function Result({ item }) {
  const r = item.result;
  if (!r) return <section className={"card msg " + item.status}><b>{item.status === "clarify" ? "I need one detail" : "Can't answer that"}</b><p>{item.message}</p></section>;
  return <>
    <div className="chips">{(r.filters.length ? r.filters : ["No filters"]).map(f => <span key={f}>{f}</span>)}<span>{fmt(r.matched)} listings matched</span></div>
    <div className="kpis">{r.kpis.map(k => <div className="card kpi" key={k.label}><small>{k.label}</small><strong>{fmt(k.value)}</strong><small>{k.unit}</small></div>)}</div>
    {r.chart && <Chart chart={r.chart} />}
    {r.note && <p className="note">{r.note}</p>}
    {r.table && <section className="card scroll"><table><thead><tr>{r.table.columns.map(c => <th key={c}>{c}</th>)}</tr></thead>
      <tbody>{r.table.rows.map(row => <tr key={row[0]}>{row.map((c, i) => <td key={i}>{fmt(c)}</td>)}</tr>)}</tbody></table></section>}
    <details className="card"><summary>Analysis plan (trace)</summary><pre>{JSON.stringify(item.plan, null, 2)}</pre></details>
  </>;
}

function App() {
  const [q, setQ] = useState(""), [history, setHistory] = useState([]), [sel, setSel] = useState(0), [busy, setBusy] = useState(false);
  async function ask(question) {
    if (!question.trim() || busy) return;
    setBusy(true);
    const previous = [...history].reverse().find(h => h.plan)?.plan || null;
    let data;
    try {
      data = await (await fetch("/api/ask", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question, previous }) })).json();
    } catch { data = { status: "error", message: "Could not reach the server." }; }
    setHistory(h => [...h, { ...data, question }]); setSel(history.length); setQ(""); setBusy(false);
  }
  return <div className="layout">
    <aside><h1>NYC Rental Analyst</h1><p>Listing snapshot, 14 Sep 2026</p>
      <h3>Session history</h3>
      {history.map((h, i) => <button key={i} className={i === sel ? "active" : ""} onClick={() => setSel(i)}>{h.question}</button>)}
      {history.length > 0 && <button onClick={() => { setHistory([]); setSel(0); }}>New session</button>}
    </aside>
    <main>
      <form onSubmit={e => { e.preventDefault(); ask(q); }}>
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="Ask about price, availability, rooms..." maxLength={500} />
        <button disabled={busy}>{busy ? "Analysing..." : "Ask"}</button>
      </form>
      <div className="chips">{EXAMPLES.map(x => <button key={x} onClick={() => ask(x)}>{x}</button>)}</div>
      {history[sel] ? <><h2 className="q">{history[sel].question}</h2><Result item={history[sel]} /></> : <p className="note">Ask a question or pick an example.</p>}
      <small>Listed prices are not booked prices. Availability is not occupancy.</small>
    </main>
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);
