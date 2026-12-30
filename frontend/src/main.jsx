import React, { useState } from "react";
import { createRoot } from "react-dom/client";

const EXAMPLES = ["Compare median price by room type", "Median availability by borough",
  "Price distribution in Manhattan", "How many private rooms are in Brooklyn?"];
const fmt = v => v === null ? "-" : typeof v === "number" ? v.toLocaleString("en-US", { maximumFractionDigits: 2 }) : v;

const NAMES = { neighbourhood_group: "Borough", neighbourhood: "Neighbourhood", room_type: "Room type", stay_type: "Stay type",
  price: "price", availability_365: "days open for booking", minimum_nights: "minimum stay (nights)",
  number_of_reviews_ltm: "reviews in the last 12 months", number_of_reviews: "total reviews",
  reviews_per_month: "reviews per month", calculated_host_listings_count: "listings per host" };
const friendly = t => String(t).replace(/neighbourhood_group|neighbourhood|room_type|stay_type|price|availability_365|minimum_nights|number_of_reviews_ltm|number_of_reviews|reviews_per_month|calculated_host_listings_count/g, k => NAMES[k]);
const cap = t => t.charAt(0).toUpperCase() + t.slice(1);
const AGG = { median: "typical (median)", mean: "average", min: "lowest", max: "highest" };
const withUnit = (v, unit) => v === null ? "not available" : unit === "USD" ? "$" + fmt(v) : unit === "%" ? fmt(v) + "%" : `${fmt(v)} ${unit}`.trim();
const filterText = f => {
  if (f === "No filters") return f;
  const i = f.indexOf(" "), field = f.slice(0, i), rest = f.slice(i + 1);
  return `${cap(NAMES[field] || field)}: ${rest.replace(/^= /, "").replace(">=", "at least").replace("<=", "at most")}`;
};

function headline(plan, r) {
  if (!r.matched) return "No listings match your question. Try removing a filter.";
  const m = plan.metrics[0], scope = r.filters.length ? " (for the filters shown below)" : "";
  const first = r.chart?.data[0], side = plan.sort === "asc" ? "lowest" : "highest";
  if (plan.operation === "correlation") return `The correlation between ${NAMES[m]} and ${NAMES[plan.metrics[1]]} is ${fmt(r.kpis[0].value)}${scope}. This does not show that one causes the other.`;
  if (plan.operation === "distribution" && r.kpis.length) return `The typical (median) ${NAMES[m]} is ${withUnit(r.kpis[0].value, r.kpis[0].unit)}${scope}.`;
  if (first && plan.agg === "share") return `${first.label} has the ${side} share of listings: ${fmt(first.value)}%${scope}.`;
  if (first && plan.agg === "count") return `${first.label} has the ${side} number of listings: ${fmt(first.value)}${scope}.`;
  if (first) return `${first.label} has the ${side} ${AGG[plan.agg]} ${NAMES[m]}: ${withUnit(first.value, r.chart.unit)}${scope}.`;
  if (plan.agg === "count" && r.kpis.length) return `${fmt(r.kpis[0].value)} listings match your question.`;
  if (r.kpis.length) return `The ${AGG[plan.agg]} ${NAMES[m]} is ${withUnit(r.kpis[0].value, r.kpis[0].unit)}${scope}.`;
  return r.note;
}

function Welcome() {
  return <section className="card"><h2>Welcome</h2>
    <p>Explore 29,918 New York City Airbnb listings by asking questions in plain English. No charts to set up.</p>
    <ol><li>Type a question, or tap an example above.</li><li>Read the answer, chart and table.</li><li>Ask a follow-up, such as "only Brooklyn".</li></ol>
    <p><b>You can ask about:</b> listed price, room type, borough, neighbourhood, days open for booking, minimum stay and reviews.</p>
    <p><b>It can't tell you:</b> actual bookings, income, or future prices.</p></section>;
}

function Chart({ chart }) {
  const max = Math.max(...chart.data.map(d => d.value), 1);
  return <section className="card"><h2>{cap(friendly(chart.title))}</h2>
    {chart.data.map(d => <div className="row" key={d.label}>
      <span className="name">{d.label}</span>
      <span className="track"><span className="bar" style={{ width: `${(d.value / max) * 100}%` }} /></span>
      <span className="val">{fmt(d.value)}</span></div>)}
    <small>Unit: {chart.unit}</small></section>;
}

function Result({ item }) {
  const r = item.result;
  if (!r) return <section className={"card msg " + item.status}><b>{item.status === "clarify" ? "I need one detail" : "Can't answer that"}</b><p>{item.message}</p></section>;
  const notes = r.note.match(/(Chart covers.*|Some groups.*)/)?.[0];
  return <>
    <section className="card answer"><small>Answer</small><p>{headline(item.plan, r)}</p></section>
    <div className="chips">{(r.filters.length ? r.filters : ["No filters"]).map(f => <span key={f}>{filterText(f)}</span>)}<span>{fmt(r.matched)} listings matched</span></div>
    <div className="kpis">{r.kpis.map(k => <div className="card kpi" key={k.label}><small>{k.label.startsWith("Valid") ? "Listings used" : cap(friendly(k.label))}</small><strong>{fmt(k.value)}</strong><small>{k.unit}</small></div>)}</div>
    {r.chart && <Chart chart={r.chart} />}
    {notes && <p className="note">{notes}</p>}
    {r.table && <section className="card scroll"><table><thead><tr>{r.table.columns.map(c => <th key={c}>{cap(friendly(c).replace("valid rows", "listings used"))}</th>)}</tr></thead>
      <tbody>{r.table.rows.map(row => <tr key={row[0]}>{row.map((c, i) => <td key={i}>{fmt(c)}</td>)}</tr>)}</tbody></table></section>}
    <details className="card"><summary>How was this calculated?</summary><p>The AI turned your question into this plan. Python code then calculated the numbers from the cleaned data.</p><pre>{JSON.stringify(item.plan, null, 2)}</pre></details>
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
    <aside><h1>NYC Rental Analyst</h1><p>Ask about New York City Airbnb listings in plain English: prices, room types, areas and availability.</p><small>Data: listing snapshot, 14 Sep 2026</small>
      <h3>Session history</h3>
      {history.map((h, i) => <button key={i} className={i === sel ? "active" : ""} onClick={() => setSel(i)}>{h.question}</button>)}
      {history.length > 0 && <button onClick={() => { setHistory([]); setSel(0); }}>New session</button>}
    </aside>
    <main>
      <form onSubmit={e => { e.preventDefault(); ask(q); }}>
        <input value={q} onChange={e => setQ(e.target.value)} placeholder="e.g. Price of a private room in Brooklyn?" maxLength={500} />
        <button disabled={busy}>{busy ? "Analysing..." : "Ask"}</button>
      </form>
      <div className="chips">{EXAMPLES.map(x => <button key={x} onClick={() => ask(x)}>{x}</button>)}</div>
      {history[sel] ? <><h2 className="q">{history[sel].question}</h2><Result item={history[sel]} /></> : <Welcome />}
      <small>Listed prices are not booked prices. Availability is not occupancy.</small>
    </main>
  </div>;
}
createRoot(document.getElementById("root")).render(<App />);
