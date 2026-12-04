import { useEffect, useState } from "react";
import { api, type Metrics } from "../api";
import { Brand } from "../App";

const pct = (v: number | null | undefined): string => (v == null ? "n/a" : `${(v * 100).toFixed(1)}%`);

export default function Admin() {
  const [m, setM] = useState<Metrics | null>(null);
  const [error, setError] = useState("");
  useEffect(() => { api<Metrics>("/admin/metrics").then(setM).catch((e: Error) => setError(e.message)); }, []);

  if (error) return <main className="shell"><div className="topbar"><Brand /></div><p className="error">{error}</p></main>;
  if (!m) return <main className="shell" aria-busy="true" />;

  const top = Math.max(...m.funnel.map((s) => s.count), 1);
  const maxWeek = Math.max(0, ...m.retention.flatMap((c) => Object.keys(c.weeks).map(Number)));
  const t = m.trips;

  return (
    <main className="shell wide">
      <div className="topbar"><Brand /><span className="muted small">Dashboard</span></div>
      <div className="stack-lg">
        <section className="stack">
          <h2>Funnel</h2>
          <p className="muted small">Distinct people at each step, all time. The step with the lowest "of previous" is where to run the next experiment.</p>
          <div className="card scroll">
            <table>
              <thead><tr><th>Step</th><th className="num">People</th><th className="num">Of previous</th><th style={{ width: "35%" }} /></tr></thead>
              <tbody>
                {m.funnel.map((s) => (
                  <tr key={s.key}>
                    <td>{s.label}</td><td className="num">{s.count}</td><td className="num">{pct(s.of_previous)}</td>
                    <td><div className="bar" style={{ width: `${(s.count / top) * 100}%` }} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="stack">
          <h2>Trips</h2>
          <div className="stats">
            <div className="card stat"><strong>{pct(t.match_rate)}</strong><span className="muted small">of past person-trips were matched ({t.matched_person_trips} of {t.past_person_trips})</span></div>
            <div className="card stat"><strong>{t.matched_cabs}</strong><span className="muted small">shared cabs so far</span></div>
            <div className="card stat"><strong>{t.avg_group_size ?? "n/a"}</strong><span className="muted small">riders per shared cab</span></div>
            <div className="card stat"><strong>{pct(t.repeat_rate)}</strong><span className="muted small">of riders used it on 2+ travel days ({t.repeat_riders} of {t.riders})</span></div>
            <div className="card stat"><strong>₹{t.estimated_rupees_saved.toLocaleString("en-IN")}</strong><span className="muted small">saved, estimated from the fare table</span></div>
          </div>
        </section>

        <section className="stack">
          <h2>By week</h2>
          <div className="card scroll">
            <table>
              <thead><tr><th>Week of</th><th className="num">New sign-ins</th><th className="num">Active riders</th><th className="num">Person-trips</th></tr></thead>
              <tbody>
                {m.weekly.map((w) => <tr key={w.week}><td>{w.week}</td><td className="num">{w.new_users}</td><td className="num">{w.active_users}</td><td className="num">{w.person_trips}</td></tr>)}
              </tbody>
            </table>
          </div>
        </section>

        <section className="stack">
          <h2>Retention</h2>
          <p className="muted small">Share of each sign-up week that posted or joined a trip N weeks later. Travel is seasonal, so read this next to the repeat-rider number above.</p>
          <div className="card scroll">
            <table>
              <thead><tr><th>Signed up week of</th><th className="num">People</th>{Array.from({ length: maxWeek + 1 }, (_, i) => <th key={i} className="heat">W{i}</th>)}</tr></thead>
              <tbody>
                {m.retention.map((c) => (
                  <tr key={c.cohort}>
                    <td>{c.cohort}</td><td className="num">{c.size}</td>
                    {Array.from({ length: maxWeek + 1 }, (_, i) => {
                      const v = c.weeks[String(i)];
                      return <td key={i} className="heat" style={v ? { background: `color-mix(in srgb, var(--yellow) ${Math.round(v * 100)}%, transparent)` } : undefined}>{v == null ? "" : pct(v)}</td>;
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="stack">
          <h2>Experiments</h2>
          {m.experiments.map((e) => (
            <div key={e.experiment} className="card stack scroll">
              <h3>{e.experiment}</h3>
              <table>
                <thead><tr><th>Variant</th><th className="num">Visitors</th><th className="num">Signed in</th><th className="num">Rate</th><th className="num">Posted or joined</th><th className="num">Rate</th></tr></thead>
                <tbody>
                  {e.arms.map((a) => (
                    <tr key={a.variant}><td>{a.variant}</td><td className="num">{a.exposed}</td><td className="num">{a.signed_up}</td><td className="num">{pct(a.signup_rate)}</td><td className="num">{a.activated}</td><td className="num">{pct(a.activation_rate)}</td></tr>
                  ))}
                </tbody>
              </table>
              <p className="muted small">
                p-value, sign-in: {e.p_signup ?? "n/a"}. p-value, posted or joined: {e.p_activation ?? "n/a"}.
                Call a winner only below 0.05 and after the sample size you fixed in advance (see docs/04-experiment-log.md).
              </p>
            </div>
          ))}
        </section>
      </div>
    </main>
  );
}
