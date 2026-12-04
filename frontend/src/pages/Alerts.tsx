import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, type Notif } from "../api";
import { Brand, useSession } from "../App";
import { ago } from "../time";

export default function Alerts() {
  const { refreshUnread } = useSession();
  const [items, setItems] = useState<Notif[] | null>(null);

  useEffect(() => {
    api<{ items: Notif[] }>("/notifications")
      .then((n) => { setItems(n.items); return api("/notifications/read", "POST"); })
      .then(refreshUnread)
      .catch(() => setItems([]));
  }, [refreshUnread]);

  return (
    <main className="shell">
      <div className="topbar"><Brand /></div>
      <div className="stack">
        <h2>Alerts</h2>
        {items?.length === 0 && (
          <div className="board"><p className="empty">Nothing yet. You will hear here when someone joins your cab or posts a trip that fits yours.</p></div>
        )}
        {items?.map((n) => {
          const body = (
            <>
              <h3>{n.title}{!n.read && <span className="badge" style={{ verticalAlign: "0.1em" }}>new</span>}</h3>
              <p className="muted small">{n.body}</p>
              <p className="muted small">{ago(n.created_at)}</p>
            </>
          );
          return n.pool_id
            ? <Link key={n.id} to={`/pool/${n.pool_id}`} className="card" style={{ textDecoration: "none" }}>{body}</Link>
            : <div key={n.id} className="card">{body}</div>;
        })}
      </div>
    </main>
  );
}
