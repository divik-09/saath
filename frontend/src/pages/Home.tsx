import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Pool } from "../api";
import { Brand, useSession } from "../App";
import { routeText, TripRow } from "../components/TripRow";
import { fmtDay } from "../time";

export default function Home() {
  const { config, me, setMe } = useSession();
  const [mine, setMine] = useState<Pool[] | null>(null);
  const [board, setBoard] = useState<Pool[]>([]);

  const load = useCallback(() => {
    api<Pool[]>("/pools/mine").then(setMine).catch(() => setMine([]));
    api<Pool[]>("/board").then(setBoard).catch(() => undefined);
  }, []);
  useEffect(load, [load]);

  const signOut = () => api("/auth/logout", "POST").then(() => setMe(null));
  const confirm = (pool: Pool, happened: boolean) => api(`/pools/${pool.id}/confirm`, "POST", { happened }).then(load);

  const upcoming = mine?.filter((p) => !p.departed) ?? [];
  const toConfirm = mine?.filter(
    (p) => p.departed && p.seats_taken > 1 && p.members?.find((m) => m.user_id === me.id)?.happened == null) ?? [];
  const others = board.filter((p) => !p.is_member);

  return (
    <main className="shell">
      <div className="topbar">
        <Brand />
        <span className="small">
          {me.is_admin && <><Link to="/admin">Dashboard</Link>{" "}</>}
          <button className="linkish" onClick={signOut}>Sign out</button>
        </span>
      </div>

      <div className="stack-lg">
        {toConfirm.map((p) => (
          <section key={p.id} className="card stack">
            <h3>Did you share this cab?</h3>
            <p className="muted small">{routeText(p, config).place}, {routeText(p, config).sub}, {fmtDay(p.window_start)}. Your answer tells us whether matches turn into real trips.</p>
            <div className="row">
              <button className="btn" onClick={() => confirm(p, true)}>Yes, we went</button>
              <button className="btn quiet" onClick={() => confirm(p, false)}>No, it fell through</button>
            </div>
          </section>
        ))}

        <section className="stack">
          <h2>My trips</h2>
          {mine && upcoming.length === 0 && (
            <div className="board">
              <p className="empty">No trips yet. Say when you are leaving and see who else is going that way.</p>
            </div>
          )}
          {upcoming.length > 0 && (
            <div className="board">
              {upcoming.map((p) => (
                <TripRow key={p.id} pool={p} config={config} to={`/pool/${p.id}`}
                  extra={p.seats_taken === 1 ? <span className="sub">Waiting for someone to join</span> : <span className="tag">Matched</span>} />
              ))}
            </div>
          )}
          <Link className="btn" to="/find">Find a cab</Link>
        </section>

        {others.length > 0 && (
          <section className="stack">
            <h2>Leaving soon</h2>
            <div className="board">{others.map((p) => <TripRow key={p.id} pool={p} config={config} to={`/pool/${p.id}`} />)}</div>
          </section>
        )}
      </div>
    </main>
  );
}
