export type Place = { id: string; name: string; code: string; fare: number };
export type Config = {
  app_name: string; campus: string; places: Place[]; capacity: number;
  google_client_id: string; dev_login: boolean; allowed_domains: string[];
};
export type Me = { id: number; email: string; name: string; phone: string | null; onboarded: boolean; is_admin: boolean };
export type Member = { user_id: number; name: string; seats: number; phone: string | null; happened: boolean | null };
export type Direction = "from_campus" | "to_campus";
export type Pool = {
  id: number; place_id: string; direction: Direction; window_start: string; window_end: string;
  capacity: number; seats_taken: number; seats_left: number; status: "open" | "full" | "cancelled";
  note: string | null; fare_estimate: number; per_head_now: number; is_member: boolean; departed: boolean;
  members?: Member[]; score?: number; shared_minutes?: number; hint?: string;
};
export type SearchResult = { matches: Pool[]; near: Pool[] };
export type Notif = { id: number; kind: string; title: string; body: string; pool_id: number | null; created_at: string; read: boolean };
export type TripRequest = { place_id: string; direction: Direction; earliest: string; latest: string; seats: number; note?: string };

export type Metrics = {
  funnel: { key: string; label: string; count: number; of_previous: number | null }[];
  trips: {
    past_person_trips: number; matched_person_trips: number; match_rate: number | null; matched_cabs: number;
    avg_group_size: number | null; estimated_rupees_saved: number; riders: number; repeat_riders: number; repeat_rate: number | null;
  };
  weekly: { week: string; new_users: number; person_trips: number; active_users: number }[];
  retention: { cohort: string; size: number; weeks: Record<string, number> }[];
  experiments: {
    experiment: string; p_signup: number | null; p_activation: number | null;
    arms: { variant: string; exposed: number; signed_up: number; activated: number; signup_rate: number | null; activation_rate: number | null }[];
  }[];
};

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export async function api<T>(path: string, method = "GET", body?: unknown): Promise<T> {
  const res = await fetch(`/api${path}`, {
    method,
    credentials: "same-origin",
    headers: body ? { "Content-Type": "application/json" } : undefined,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let message = "Something went wrong. Check your connection and try again.";
    try {
      const data = await res.json();
      if (typeof data.detail === "string") message = data.detail;
      else if (Array.isArray(data.detail) && data.detail[0]?.msg) message = String(data.detail[0].msg).replace(/^Value error, /, "");
    } catch { /* keep the default message */ }
    throw new ApiError(res.status, message);
  }
  return res.json() as Promise<T>;
}

/** A stable random id for this browser, so visits before sign-in can be tied to the account later. */
export function anonId(): string {
  let id = localStorage.getItem("saath_anon");
  if (!id) {
    id = crypto.randomUUID();
    localStorage.setItem("saath_anon", id);
  }
  return id;
}

export function track(name: string, props: Record<string, unknown> = {}): void {
  api("/events", "POST", { name, anon_id: anonId(), props }).catch(() => undefined);
}
