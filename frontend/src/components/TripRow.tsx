import { Link } from "react-router-dom";
import type { Config, Pool } from "../api";
import { fmtDay, fmtTime } from "../time";

export function Pips({ taken, capacity, big }: { taken: number; capacity: number; big?: boolean }) {
  return (
    <span className={big ? "pips big" : "pips"} role="img" aria-label={`${taken} of ${capacity} seats taken`}>
      {Array.from({ length: capacity }, (_, i) => <span key={i} className={i < taken ? "pip taken" : "pip"} />)}
    </span>
  );
}

export function routeText(pool: Pool, config: Config): { place: string; code: string; sub: string } {
  const place = config.places.find((p) => p.id === pool.place_id);
  return {
    place: place?.name ?? pool.place_id,
    code: place?.code ?? "",
    sub: pool.direction === "from_campus" ? "from campus" : "to campus",
  };
}

export function seatsLeftText(pool: Pool): string {
  if (pool.status === "full" || pool.seats_left === 0) return "Full";
  return pool.seats_left === 1 ? "1 seat left" : `${pool.seats_left} seats left`;
}

/** One line of the board. Links to the trip when `to` is given. */
export function TripRow({ pool, config, to, extra }: { pool: Pool; config: Config; to?: string; extra?: React.ReactNode }) {
  const r = routeText(pool, config);
  const names = pool.members?.map((m) => m.name.split(" ")[0]).join(", ");
  const body = (
    <>
      <div className="trip-when">
        <div className="day">{fmtDay(pool.window_start)}</div>
        <div className="time">{fmtTime(pool.window_start)}</div>
        <div className="until">to {fmtTime(pool.window_end)}</div>
      </div>
      <div className="trip-where">
        <div className="place">{r.place}<span className="code">{r.code}</span></div>
        <div className="sub">{r.sub}{names ? `, with ${names}` : ""}</div>
        {extra}
      </div>
      <div className="trip-seats">
        <Pips taken={pool.seats_taken} capacity={pool.capacity} />
        <div className="left">{seatsLeftText(pool)}</div>
      </div>
    </>
  );
  return to ? <Link className="trip" to={to}>{body}</Link> : <div className="trip">{body}</div>;
}
