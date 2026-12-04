"""Everything that changes a pool. Each function is one database transaction.

Concurrency rule: any change to a pool first takes a row lock on it (SELECT ... FOR UPDATE),
then re-reads its members. Two people tapping "Join" on the last seat at the same moment are
therefore handled one after the other, and the second one is told the cab is full.
When several pools must be locked, they are always locked in id order so two requests can
never wait on each other in a circle (deadlock).
"""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from .matching import MIN_OVERLAP_MIN, NEAR_MISS_GAP_MIN, Window, classify, intersect, overlap_minutes, score, shift_hint
from .models import Event, Pool, PoolMember, User
from .notify import notify
from .places import CAB_CAPACITY, CAMPUS, PLACES

IST = ZoneInfo("Asia/Kolkata")


class PoolError(Exception):
    def __init__(self, status: int, detail: str):
        self.status, self.detail = status, detail


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def first_name(user: User) -> str:
    return user.name.split()[0]


def fmt_window(start: datetime, end: datetime) -> str:
    s, e = start.astimezone(IST), end.astimezone(IST)
    clock = lambda d: d.strftime("%I:%M %p").lstrip("0").lower()
    return f"{s.strftime('%a %d %b').replace(' 0', ' ')}, {clock(s)} to {clock(e)}"


def route_label(pool: Pool) -> str:
    place = PLACES[pool.place_id]["name"]
    return f"{CAMPUS} to {place}" if pool.direction == "from_campus" else f"{place} to {CAMPUS}"


def log_event(db: Session, name: str, user_id: int | None = None, anon_id: str | None = None, **props) -> None:
    db.add(Event(name=name, user_id=user_id, anon_id=anon_id, props=props))


# ---------- reading ----------

def _with_members():
    return selectinload(Pool.members).selectinload(PoolMember.user)


def serialize_pool(pool: Pool, viewer_id: int | None, names: bool = True) -> dict:
    members = pool.active_members
    is_member = viewer_id is not None and any(m.user_id == viewer_id for m in members)
    taken = sum(m.seats for m in members)
    fare = PLACES[pool.place_id]["fare"]
    out = {
        "id": pool.id,
        "place_id": pool.place_id,
        "direction": pool.direction,
        "window_start": pool.window_start,
        "window_end": pool.window_end,
        "capacity": pool.capacity,
        "seats_taken": taken,
        "seats_left": pool.capacity - taken,
        "status": pool.status,
        "note": pool.note,
        "fare_estimate": fare,
        "per_head_now": round(fare / max(taken, 1)),
        "is_member": is_member,
        "departed": pool.window_end <= now_utc(),
    }
    if names:  # signed-in campus users see first names; phone numbers only inside the pool
        out["members"] = [
            {
                "user_id": m.user_id,
                "name": m.user.name if is_member else first_name(m.user),
                "seats": m.seats,
                "phone": m.user.phone if is_member else None,
                "earliest": m.earliest if is_member else None,
                "latest": m.latest if is_member else None,
                "happened": m.happened if is_member else None,
            }
            for m in members
        ]
    return out


def get_pool(db: Session, pool_id: int) -> Pool:
    pool = db.scalar(select(Pool).options(_with_members()).where(Pool.id == pool_id))
    if pool is None:
        raise PoolError(404, "That trip does not exist")
    return pool


def my_pools(db: Session, user_id: int) -> list[Pool]:
    q = (
        select(Pool).options(_with_members())
        .join(PoolMember, PoolMember.pool_id == Pool.id)
        .where(PoolMember.user_id == user_id, PoolMember.left_at.is_(None), Pool.status != "cancelled")
        .order_by(Pool.window_start)
    )
    return list(db.scalars(q).unique())


def board(db: Session, days: int = 21) -> list[Pool]:
    """Upcoming pools with a free seat, soonest first."""
    now = now_utc()
    q = (
        select(Pool).options(_with_members())
        .where(Pool.status == "open", Pool.window_end > now, Pool.window_start < now + timedelta(days=days))
        .order_by(Pool.window_start).limit(100)
    )
    return list(db.scalars(q))


def find_candidates(db: Session, user_id: int, place_id: str, direction: str, win: Window, seats: int) -> dict:
    """Pools the rider can join now ("matches") and ones a small time shift would unlock ("near")."""
    slack = timedelta(minutes=NEAR_MISS_GAP_MIN)
    q = select(Pool).options(_with_members()).where(
        Pool.place_id == place_id, Pool.direction == direction, Pool.status == "open",
        Pool.window_end > now_utc(), Pool.window_start < win.end + slack, Pool.window_end > win.start - slack,
    )
    matches, near = [], []
    for pool in db.scalars(q):
        if any(m.user_id == user_id for m in pool.active_members):
            continue
        pw = Window(pool.window_start, pool.window_end)
        kind = classify(win, seats, pw, pool.capacity - pool.seats_taken)
        if kind == "match":
            item = serialize_pool(pool, user_id)
            item["score"] = score(win, seats, pw, pool.seats_taken, pool.capacity)
            item["shared_minutes"] = round(overlap_minutes(win, pw))
            matches.append(item)
        elif kind == "near":
            item = serialize_pool(pool, user_id)
            item["hint"] = shift_hint(win, pw)
            near.append(item)
    matches.sort(key=lambda p: -p["score"])
    near.sort(key=lambda p: p["window_start"])
    return {"matches": matches, "near": near}


# ---------- writing ----------

def _lock_pools(db: Session, ids: list[int]) -> dict[int, Pool]:
    """Row-lock pools in id order and return fresh copies with their members."""
    q = (
        select(Pool).where(Pool.id.in_(ids)).order_by(Pool.id)
        .with_for_update().execution_options(populate_existing=True)
    )
    pools = {p.id: p for p in db.scalars(q)}
    for p in pools.values():  # members must be read after the lock is held
        db.refresh(p, ["members"])
    return pools


def _overlapping_own_pools(db: Session, user_id: int, place_id: str, direction: str, win: Window) -> list[Pool]:
    q = (
        select(Pool).options(selectinload(Pool.members))
        .join(PoolMember, PoolMember.pool_id == Pool.id)
        .where(
            PoolMember.user_id == user_id, PoolMember.left_at.is_(None),
            Pool.place_id == place_id, Pool.direction == direction, Pool.status.in_(("open", "full")),
            Pool.window_start < win.end, Pool.window_end > win.start,
        )
    )
    return list(db.scalars(q).unique())


def create_pool(db: Session, user: User, place_id: str, direction: str, win: Window, seats: int, note: str | None) -> Pool:
    if _overlapping_own_pools(db, user.id, place_id, direction, win):
        raise PoolError(409, "You already have a trip on this route at that time")
    pool = Pool(
        place_id=place_id, direction=direction, window_start=win.start, window_end=win.end,
        capacity=CAB_CAPACITY, status="open", note=note, created_by=user.id,
    )
    pool.members.append(PoolMember(user_id=user.id, seats=seats, earliest=win.start, latest=win.end))
    db.add(pool)
    db.flush()

    # Tell people riding alone on the same route that a possible partner just appeared.
    others = find_candidates(db, user.id, place_id, direction, win, seats)
    for item in others["matches"] + others["near"]:
        if len(item["members"]) != 1:
            continue
        solo_owner = db.get(User, item["members"][0]["user_id"])
        notify(
            db, solo_owner, "new_match", f"{first_name(user)} is also going: {route_label(pool)}",
            f"They can leave {fmt_window(win.start, win.end)}. Open their trip to share the cab.", pool.id,
        )
    log_event(db, "trip_posted", user.id, pool_id=pool.id, place_id=place_id, direction=direction)
    db.commit()
    return get_pool(db, pool.id)


def join_pool(db: Session, user: User, pool_id: int, win: Window, seats: int) -> Pool:
    target = db.get(Pool, pool_id)
    if target is None or target.status == "cancelled":
        raise PoolError(404, "That trip is no longer available")
    # The rider's own pools on this route are merged into the one they join, so lock them too.
    own_ids = [p.id for p in _overlapping_own_pools(db, user.id, target.place_id, target.direction, win)]
    locked = _lock_pools(db, sorted({pool_id, *own_ids}))
    pool = locked[pool_id]

    members = pool.active_members
    if pool.status == "cancelled":
        raise PoolError(404, "That trip is no longer available")
    if pool.window_end <= now_utc():
        raise PoolError(409, "That trip has already left")
    if any(m.user_id == user.id for m in members):
        raise PoolError(409, "You are already in this cab")
    taken = sum(m.seats for m in members)
    if pool.status != "open" or taken + seats > pool.capacity:
        raise PoolError(409, "This cab just filled up")
    pool_win = Window(pool.window_start, pool.window_end)
    if overlap_minutes(win, pool_win) < MIN_OVERLAP_MIN:
        raise PoolError(409, "Your time window does not overlap with this cab")

    for own in (locked[i] for i in own_ids if i != pool_id):
        mine = [m for m in own.active_members if m.user_id == user.id]
        if len(own.active_members) > 1:  # already sharing another cab at that time: do not silently abandon it
            raise PoolError(409, "You are already sharing another cab at that time. Leave it first.")
        for m in mine:
            m.left_at = now_utc()
        own.status = "cancelled"

    pool.members.append(PoolMember(user_id=user.id, seats=seats, earliest=win.start, latest=win.end))
    shared = intersect([pool_win, win])
    pool.window_start, pool.window_end = shared.start, shared.end
    if taken + seats == pool.capacity:
        pool.status = "full"
    db.flush()

    people = taken + seats
    for m in members:
        notify(
            db, m.user, "joined", f"{first_name(user)} joined your cab: {route_label(pool)}",
            f"{people} of {pool.capacity} seats taken. You now leave {fmt_window(shared.start, shared.end)}."
            + (" The cab is full." if pool.status == "full" else ""), pool.id,
        )
    log_event(db, "pool_joined", user.id, pool_id=pool.id, size_after=people)
    db.commit()
    return get_pool(db, pool.id)


def leave_pool(db: Session, user: User, pool_id: int) -> None:
    pool = _lock_pools(db, [pool_id]).get(pool_id)
    if pool is None:
        raise PoolError(404, "That trip does not exist")
    mine = next((m for m in pool.active_members if m.user_id == user.id), None)
    if mine is None:
        raise PoolError(409, "You are not in this cab")
    if pool.window_end <= now_utc():
        raise PoolError(409, "That trip has already left")
    mine.left_at = now_utc()
    remaining = [m for m in pool.active_members if m.id != mine.id]
    if not remaining:
        pool.status = "cancelled"
    else:
        shared = intersect([Window(m.earliest, m.latest) for m in remaining])
        pool.window_start, pool.window_end = shared.start, shared.end
        pool.status = "open"
        for m in remaining:
            notify(
                db, m.user, "left", f"{first_name(user)} left your cab: {route_label(pool)}",
                f"A seat is free again. You leave {fmt_window(shared.start, shared.end)}.", pool.id,
            )
    log_event(db, "pool_left", user.id, pool_id=pool.id)
    db.commit()


def change_window(db: Session, user: User, pool_id: int, win: Window) -> Pool:
    """Shift your own window. Allowed only if everyone in the cab still shares enough time."""
    pool = _lock_pools(db, [pool_id]).get(pool_id)
    if pool is None:
        raise PoolError(404, "That trip does not exist")
    mine = next((m for m in pool.active_members if m.user_id == user.id), None)
    if mine is None:
        raise PoolError(409, "You are not in this cab")
    others = [Window(m.earliest, m.latest) for m in pool.active_members if m.id != mine.id]
    shared = intersect(others + [win])
    if shared is None or (others and shared.minutes < MIN_OVERLAP_MIN):
        raise PoolError(409, "That window no longer overlaps with the others in this cab")
    mine.earliest, mine.latest = win.start, win.end
    pool.window_start, pool.window_end = shared.start, shared.end
    db.commit()
    return get_pool(db, pool.id)


def confirm_trip(db: Session, user: User, pool_id: int, happened: bool) -> None:
    pool = get_pool(db, pool_id)
    mine = next((m for m in pool.active_members if m.user_id == user.id), None)
    if mine is None:
        raise PoolError(409, "You are not in this cab")
    if pool.window_start > now_utc():
        raise PoolError(409, "This trip has not started yet")
    mine.happened, mine.confirmed_at = happened, now_utc()
    log_event(db, "trip_confirmed", user.id, pool_id=pool.id, happened=happened)
    db.commit()
