import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, track, type Direction, type Pool, type SearchResult, type TripRequest } from "../api";
import { Brand, useSession } from "../App";
import { TripRow } from "../components/TripRow";
import { istDate, roundedTime, toISO } from "../time";

export default function Find() {
  const { config } = useSession();
  const navigate = useNavigate();
  const [direction, setDirection] = useState<Direction>("from_campus");
  const [place, setPlace] = useState(config.places[0].id);
  const [date, setDate] = useState(istDate(new Date(Date.now() + 86400000)));
  const [from, setFrom] = useState(roundedTime(60));
  const [to, setTo] = useState(roundedTime(180));
  const [seats, setSeats] = useState(1);
  const [note, setNote] = useState("");
  const [result, setResult] = useState<SearchResult | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => track("post_start"), []);

  // A window that crosses midnight (11 pm to 1 am) ends on the next day.
  const request = (): TripRequest => {
    const endDate = to <= from ? istDate(new Date(new Date(toISO(date, "12:00")).getTime() + 86400000)) : date;
    return { place_id: place, direction, earliest: toISO(date, from), latest: toISO(endDate, to), seats, note: note.trim() || undefined };
  };

  const run = async (action: () => Promise<void>) => {
    setBusy(true);
    setError("");
    try { await action(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const search = () => run(async () => setResult(await api<SearchResult>("/search", "POST", request())));
  const post = () => run(async () => navigate(`/pool/${(await api<Pool>("/pools", "POST", request())).id}`));
  const join = (pool: Pool) => run(async () => {
    const { earliest, latest } = request();
    await api(`/pools/${pool.id}/join`, "POST", { earliest, latest, seats });
    navigate(`/pool/${pool.id}`);
  });
  const edit = <T,>(set: (v: T) => void) => (v: T) => { set(v); setResult(null); };

  return (
    <main className="shell">
      <div className="topbar"><Brand /></div>
      <div className="stack-lg">
        <h2>When are you leaving?</h2>

        <div className="stack">
          <div className="seg" role="group" aria-label="Direction">
            <button aria-pressed={direction === "from_campus"} onClick={() => edit(setDirection)("from_campus")}>Leaving campus</button>
            <button aria-pressed={direction === "to_campus"} onClick={() => edit(setDirection)("to_campus")}>Coming to campus</button>
          </div>

          <div className="label">
            {direction === "from_campus" ? "Going to" : "Coming from"}
            <div className="chips" role="group">
              {config.places.map((p) => (
                <button key={p.id} aria-pressed={place === p.id} onClick={() => edit(setPlace)(p.id)}>{p.name}</button>
              ))}
            </div>
          </div>

          <label>Date<input type="date" value={date} min={istDate(new Date())} onChange={(e) => edit(setDate)(e.target.value)} /></label>

          <div className="label">
            I can leave between
            <div className="row">
              <input type="time" aria-label="Earliest time" value={from} step={300} onChange={(e) => edit(setFrom)(e.target.value)} />
              <input type="time" aria-label="Latest time" value={to} step={300} onChange={(e) => edit(setTo)(e.target.value)} />
            </div>
            <span className="hint">A wider window finds more people. You agree on the exact time once matched.</span>
          </div>

          <div className="label">
            Seats you need
            <div className="seg" role="group">
              {[1, 2, 3].map((n) => <button key={n} aria-pressed={seats === n} onClick={() => edit(setSeats)(n)}>{n}</button>)}
            </div>
          </div>

          {error && <p className="error" role="alert">{error}</p>}
          {!result && <button className="btn" onClick={search} disabled={busy}>Find people going my way</button>}
        </div>

        {result && (
          <div className="stack-lg" aria-live="polite">
            {result.matches.length > 0 && (
              <section className="stack">
                <h3>{result.matches.length === 1 ? "1 cab fits your time" : `${result.matches.length} cabs fit your time`}</h3>
                {result.matches.map((p) => (
                  <div className="board" key={p.id}>
                    <TripRow pool={p} config={config} extra={<span className="sub">About ₹{Math.round(p.fare_estimate / (p.seats_taken + seats))} each if you join</span>} />
                    <div style={{ padding: "0 1rem 1rem" }}>
                      <button className="btn" onClick={() => join(p)} disabled={busy}>Join this cab</button>
                    </div>
                  </div>
                ))}
              </section>
            )}

            {result.near.length > 0 && (
              <section className="stack">
                <h3>Close, if you shift your time</h3>
                <div className="board">
                  {result.near.map((p) => <TripRow key={p.id} pool={p} config={config} extra={<span className="sub">{p.hint}</span>} />)}
                </div>
              </section>
            )}

            <section className="stack">
              {result.matches.length === 0 && (
                <p className="muted">
                  Nobody has posted that time yet. Post your trip and you will get an alert when someone going your way shows up.
                </p>
              )}
              <label>
                Note for co-riders <span className="hint">Optional. Flight time, luggage, hostel gate.</span>
                <input value={note} maxLength={200} onChange={(e) => setNote(e.target.value)} placeholder="Flight at 6:40 pm, one big bag" />
              </label>
              <button className={result.matches.length ? "btn quiet" : "btn"} onClick={post} disabled={busy}>
                {result.matches.length ? "Post my own trip instead" : "Post my trip"}
              </button>
            </section>
          </div>
        )}
      </div>
    </main>
  );
}
