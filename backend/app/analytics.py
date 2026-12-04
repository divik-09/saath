"""Product metrics, computed straight from the tables with SQL.

Definitions (keep these in sync with docs/02-prd.md):
- person-trip: one rider's seat booking in a pool that was not cancelled.
- matched: the pool ended with two or more riders.
- completed: the rider confirmed afterwards that the shared trip happened.
- active in a week: posted or joined at least one trip that week (India time).
"""
import math

from sqlalchemy import text
from sqlalchemy.orm import Session

from .experiments import EXPERIMENTS
from .places import PLACES

SIZES = "SELECT pool_id, count(*) AS n FROM pool_members WHERE left_at IS NULL GROUP BY pool_id"


def funnel(db: Session) -> list[dict]:
    row = db.execute(text(f"""
        WITH sizes AS ({SIZES})
        SELECT
          (SELECT count(DISTINCT anon_id) FROM events WHERE name = 'landing_view')                 AS visitors,
          (SELECT count(*) FROM users)                                                             AS signed_up,
          (SELECT count(*) FROM users WHERE onboarded_at IS NOT NULL)                              AS onboarded,
          (SELECT count(DISTINCT user_id) FROM events WHERE name = 'search')                       AS searched,
          (SELECT count(DISTINCT user_id) FROM pool_members)                                       AS posted_or_joined,
          (SELECT count(DISTINCT pm.user_id) FROM pool_members pm JOIN sizes s USING (pool_id)
             WHERE pm.left_at IS NULL AND s.n >= 2)                                                AS matched,
          (SELECT count(DISTINCT user_id) FROM pool_members WHERE happened IS TRUE)                AS completed
    """)).mappings().one()
    labels = [
        ("visitors", "Visited the landing page"), ("signed_up", "Signed in"), ("onboarded", "Added name and number"),
        ("searched", "Searched for a trip"), ("posted_or_joined", "Posted or joined a trip"),
        ("matched", "Got matched (cab of 2+)"), ("completed", "Confirmed a shared trip happened"),
    ]
    out, prev = [], None
    for key, label in labels:
        n = row[key]
        out.append({"key": key, "label": label, "count": n, "of_previous": round(n / prev, 4) if prev else None})
        prev = n
    return out


def trips(db: Session) -> dict:
    rows = db.execute(text(f"""
        WITH sizes AS ({SIZES})
        SELECT p.id, p.place_id, s.n
        FROM pools p JOIN sizes s ON s.pool_id = p.id
        WHERE p.status <> 'cancelled' AND p.window_end < now()
    """)).all()
    person_trips = sum(r.n for r in rows)
    matched_pools = [r for r in rows if r.n >= 2]
    matched_person_trips = sum(r.n for r in matched_pools)
    # Without pooling each rider pays a full fare; pooled, the group pays one.
    saved = sum(PLACES[r.place_id]["fare"] * (r.n - 1) for r in matched_pools if r.place_id in PLACES)
    repeat = db.execute(text("""
        WITH days AS (
          SELECT pm.user_id, count(DISTINCT (p.window_start AT TIME ZONE 'Asia/Kolkata')::date) AS d
          FROM pool_members pm JOIN pools p ON p.id = pm.pool_id GROUP BY pm.user_id)
        SELECT count(*) AS riders, count(*) FILTER (WHERE d >= 2) AS repeat_riders FROM days
    """)).one()
    return {
        "past_person_trips": person_trips,
        "matched_person_trips": matched_person_trips,
        "match_rate": round(matched_person_trips / person_trips, 4) if person_trips else None,
        "matched_cabs": len(matched_pools),
        "avg_group_size": round(matched_person_trips / len(matched_pools), 2) if matched_pools else None,
        "estimated_rupees_saved": saved,
        "riders": repeat.riders,
        "repeat_riders": repeat.repeat_riders,
        "repeat_rate": round(repeat.repeat_riders / repeat.riders, 4) if repeat.riders else None,
    }


def weekly(db: Session) -> list[dict]:
    rows = db.execute(text("""
        WITH u AS (SELECT date_trunc('week', created_at AT TIME ZONE 'Asia/Kolkata')::date AS wk, count(*) AS new_users
                   FROM users GROUP BY 1),
             a AS (SELECT date_trunc('week', joined_at AT TIME ZONE 'Asia/Kolkata')::date AS wk,
                          count(*) AS person_trips, count(DISTINCT user_id) AS active_users
                   FROM pool_members GROUP BY 1)
        SELECT coalesce(u.wk, a.wk) AS week, coalesce(u.new_users, 0) AS new_users,
               coalesce(a.person_trips, 0) AS person_trips, coalesce(a.active_users, 0) AS active_users
        FROM u FULL OUTER JOIN a ON a.wk = u.wk ORDER BY 1
    """)).mappings().all()
    return [{**r, "week": r["week"].isoformat()} for r in rows]


def retention(db: Session) -> list[dict]:
    """Weekly cohorts: of the people who signed up in week W, how many were active N weeks later."""
    sizes = dict(db.execute(text("""
        SELECT date_trunc('week', created_at AT TIME ZONE 'Asia/Kolkata')::date AS wk, count(*) FROM users GROUP BY 1
    """)).all())
    rows = db.execute(text("""
        WITH cohort AS (SELECT id, date_trunc('week', created_at AT TIME ZONE 'Asia/Kolkata')::date AS wk FROM users),
             act AS (SELECT DISTINCT user_id, date_trunc('week', joined_at AT TIME ZONE 'Asia/Kolkata')::date AS wk
                     FROM pool_members)
        SELECT c.wk AS cohort, (a.wk - c.wk) / 7 AS week_n, count(DISTINCT a.user_id) AS active
        FROM cohort c JOIN act a ON a.user_id = c.id AND a.wk >= c.wk
        GROUP BY 1, 2 ORDER BY 1, 2
    """)).all()
    out: dict = {}
    for wk in sorted(sizes):
        out[wk] = {"cohort": wk.isoformat(), "size": sizes[wk], "weeks": {}}
    for r in rows:
        out[r.cohort]["weeks"][int(r.week_n)] = round(r.active / sizes[r.cohort], 4)
    return list(out.values())


def two_proportion_p(x1: int, n1: int, x2: int, n2: int) -> float | None:
    """Two-sided p-value for a difference between two conversion rates (pooled z-test)."""
    if not n1 or not n2:
        return None
    p = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p * (1 - p) * (1 / n1 + 1 / n2))
    if se == 0:
        return None
    z = (x1 / n1 - x2 / n2) / se
    return round(math.erfc(abs(z) / math.sqrt(2)), 4)


def experiments(db: Session) -> list[dict]:
    out = []
    for key, variants in EXPERIMENTS.items():
        rows = db.execute(text("""
            SELECT e.variant,
                   count(DISTINCT e.subject) AS exposed,
                   count(DISTINCT e.subject) FILTER (WHERE u.id IS NOT NULL) AS signed_up,
                   count(DISTINCT e.subject) FILTER (WHERE EXISTS
                       (SELECT 1 FROM pool_members pm WHERE pm.user_id = u.id)) AS activated
            FROM exposures e LEFT JOIN users u ON u.anon_id = e.subject
            WHERE e.experiment = :key GROUP BY e.variant
        """), {"key": key}).mappings().all()
        by = {r["variant"]: r for r in rows}
        arms = []
        for v in variants:
            r = by.get(v, {"exposed": 0, "signed_up": 0, "activated": 0})
            n = r["exposed"]
            arms.append({
                "variant": v, "exposed": n, "signed_up": r["signed_up"], "activated": r["activated"],
                "signup_rate": round(r["signed_up"] / n, 4) if n else None,
                "activation_rate": round(r["activated"] / n, 4) if n else None,
            })
        a, b = arms[0], arms[-1]
        out.append({
            "experiment": key, "arms": arms,
            "p_signup": two_proportion_p(a["signed_up"], a["exposed"], b["signed_up"], b["exposed"]),
            "p_activation": two_proportion_p(a["activated"], a["exposed"], b["activated"], b["exposed"]),
        })
    return out


def all_metrics(db: Session) -> dict:
    return {"funnel": funnel(db), "trips": trips(db), "weekly": weekly(db),
            "retention": retention(db), "experiments": experiments(db)}
