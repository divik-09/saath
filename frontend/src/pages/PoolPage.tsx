import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, track, type Pool } from "../api";
import { Brand, useSession } from "../App";
import { Pips, routeText, seatsLeftText } from "../components/TripRow";
import { fmtDay, fmtTime } from "../time";

export default function PoolPage() {
  const { id } = useParams();
  const { config, me, refreshUnread } = useSession();
  const navigate = useNavigate();
  const [pool, setPool] = useState<Pool | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);

  const load = useCallback(() => {
    api<Pool>(`/pools/${id}`).then(setPool).catch((e: Error) => setError(e.message));
  }, [id]);
  useEffect(() => { load(); track("pool_view", { pool_id: Number(id) }); }, [load, id]);

  if (!pool) return <main className="shell"><div className="topbar"><Brand /></div>{error && <p className="error">{error}</p>}</main>;

  const r = routeText(pool, config);
  const members = pool.members ?? [];
  const act = async (fn: () => Promise<unknown>) => {
    setBusy(true);
    setError("");
    try { await fn(); load(); refreshUnread(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const join = () => act(() => api(`/pools/${pool.id}/join`, "POST", { earliest: pool.window_start, latest: pool.window_end, seats: 1 }));
  const leave = () => {
    if (window.confirm("Leave this cab? The others will be told.")) act(async () => { await api(`/pools/${pool.id}/leave`, "POST"); navigate("/"); });
  };

  const when = `${fmtDay(pool.window_start)}, ${fmtTime(pool.window_start)} to ${fmtTime(pool.window_end)}`;
  const link = `${window.location.origin}/pool/${pool.id}`;
  const shareText = `Sharing a cab: ${r.place} (${r.sub}), ${when}. ${seatsLeftText(pool)}. Join here: ${link}`;
  const share = async () => {
    track("whatsapp_click", { kind: "share", pool_id: pool.id });
    if (navigator.share) return navigator.share({ text: shareText }).catch(() => undefined);
    await navigator.clipboard.writeText(shareText);
    setCopied(true);
  };
  const chat = (phone: string) => `https://wa.me/${phone}?text=${encodeURIComponent(`Hi, we are sharing the cab on Saath: ${r.place}, ${when}.`)}`;

  return (
    <main className="shell">
      <div className="topbar"><Brand /><Link className="small" to="/">My trips</Link></div>
      <div className="stack-lg">
        <header className="stack">
          <p className="muted">{pool.direction === "from_campus" ? `Campus to ${r.place}` : `${r.place} to campus`}<span className="code">{r.code}</span></p>
          <div className="when-big">{fmtTime(pool.window_start)} to {fmtTime(pool.window_end)}</div>
          <p>{fmtDay(pool.window_start)}{pool.departed ? ", already left" : ""}</p>
          <div style={{ display: "flex", alignItems: "center", gap: "0.75rem" }}>
            <Pips taken={pool.seats_taken} capacity={pool.capacity} big />
            <span className="muted">{pool.status === "cancelled" ? "Cancelled" : seatsLeftText(pool)}</span>
          </div>
          {pool.note && <p className="card small">{pool.note}</p>}
        </header>

        {pool.status !== "cancelled" && (
          <section className="card stack">
            <div className="split">
              <span>Each pays about</span>
              <strong>₹{pool.per_head_now}</strong>
            </div>
            <p className="muted small">
              Based on roughly ₹{pool.fare_estimate} for the whole cab, split between {pool.seats_taken}
              {pool.seats_left > 0 ? `. It drops to ₹${Math.round(pool.fare_estimate / pool.capacity)} if the cab fills.` : "."} Agree the real fare with the driver.
            </p>
          </section>
        )}

        <section className="stack">
          <h3>{pool.is_member ? "In this cab" : "Who is going"}</h3>
          <ul className="people card">
            {members.map((m) => (
              <li key={m.user_id}>
                <span>{m.name}{m.user_id === me.id ? " (you)" : ""}{m.seats > 1 ? `, ${m.seats} seats` : ""}</span>
                {m.phone && m.user_id !== me.id && (
                  <a className="btn slim whatsapp" href={chat(m.phone)} target="_blank" rel="noreferrer"
                    onClick={() => track("whatsapp_click", { kind: "chat", pool_id: pool.id })}>WhatsApp</a>
                )}
              </li>
            ))}
          </ul>
          {pool.is_member && members.length === 1 && !pool.departed && (
            <p className="muted small">Nobody has joined yet. You will get an alert when someone does. Sharing the link in your hostel group helps.</p>
          )}
        </section>

        {error && <p className="error" role="alert">{error}</p>}

        {!pool.departed && pool.status !== "cancelled" && (
          <div className="stack">
            {!pool.is_member && pool.status === "open" && <button className="btn" onClick={join} disabled={busy}>Join this cab</button>}
            {!pool.is_member && pool.status === "full" && <p className="muted">This cab is full. <Link to="/find">Find another</Link>.</p>}
            {pool.seats_left > 0 && <button className="btn quiet" onClick={share}>{copied ? "Copied. Paste it in a group." : "Share this trip"}</button>}
            {pool.is_member && <button className="btn danger" onClick={leave} disabled={busy}>Leave this cab</button>}
          </div>
        )}
        {pool.status === "cancelled" && <Link className="btn" to="/find">Find a cab</Link>}
      </div>
    </main>
  );
}
