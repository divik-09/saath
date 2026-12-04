"""The race that matters: many people tapping Join on the last seat at the same moment."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier

from sqlalchemy import func, select

from app.db import SessionLocal
from app.matching import Window
from app.models import Pool, PoolMember, User
from app.services import PoolError, create_pool, join_pool


def make_user(db, name: str) -> User:
    user = User(email=f"{name}@goa.bits-pilani.ac.in", name=name, phone="919999999999",
                onboarded_at=datetime.now(timezone.utc))
    db.add(user)
    db.commit()
    return user


def window() -> Window:
    start = datetime.now(timezone.utc) + timedelta(days=1)
    return Window(start, start + timedelta(hours=2))


def race(jobs):
    """Run all jobs at the same instant, each with its own database session."""
    barrier = Barrier(len(jobs))

    def run(job):
        with SessionLocal() as session:
            barrier.wait()
            try:
                job(session)
                return "ok"
            except PoolError as e:
                return e.detail

    with ThreadPoolExecutor(len(jobs)) as pool:
        return list(pool.map(run, jobs))


def test_one_free_seat_twelve_simultaneous_joins(db):
    win = window()
    owner = make_user(db, "owner")
    pool_id = create_pool(db, owner, "goi", "from_campus", win, seats=3, note=None).id   # 1 seat left of 4
    riders = [make_user(db, f"rider{i}") for i in range(12)]

    results = race([lambda s, u=u: join_pool(s, s.get(User, u.id), pool_id, win, 1) for u in riders])

    assert results.count("ok") == 1
    assert results.count("This cab just filled up") == 11
    with SessionLocal() as s:
        seats = s.scalar(select(func.sum(PoolMember.seats)).where(PoolMember.pool_id == pool_id, PoolMember.left_at.is_(None)))
        assert seats == 4 and s.get(Pool, pool_id).status == "full"


def test_capacity_never_exceeded_with_mixed_seat_counts(db):
    win = window()
    owner = make_user(db, "owner")
    pool_id = create_pool(db, owner, "mao", "from_campus", win, seats=1, note=None).id   # 3 seats left
    riders = [make_user(db, f"r{i}") for i in range(10)]

    results = race([lambda s, u=u, n=(i % 2) + 1: join_pool(s, s.get(User, u.id), pool_id, win, n)
                    for i, u in enumerate(riders)])

    with SessionLocal() as s:
        seats = s.scalar(select(func.sum(PoolMember.seats)).where(PoolMember.pool_id == pool_id, PoolMember.left_at.is_(None)))
    assert seats <= 4 and results.count("ok") >= 2


def test_two_solo_riders_joining_each_other_do_not_deadlock(db):
    """A joins B's cab while B joins A's. Locks are taken in id order, so one wins and one is refused."""
    win = window()
    for round_no in range(8):  # repeat to give the race a fair chance to interleave badly
        a, b = make_user(db, f"a{round_no}"), make_user(db, f"b{round_no}")
        place = ["gox", "mao", "vsg", "pnj"][round_no % 4]
        direction = "from_campus" if round_no < 4 else "to_campus"
        pool_a = create_pool(db, a, place, direction, win, 1, None).id
        pool_b = create_pool(db, b, place, direction, win, 1, None).id

        results = race([lambda s: join_pool(s, s.get(User, a.id), pool_b, win, 1),
                        lambda s: join_pool(s, s.get(User, b.id), pool_a, win, 1)])

        assert results.count("ok") == 1, results
        with SessionLocal() as s:
            pools = list(s.scalars(select(Pool).where(Pool.id.in_([pool_a, pool_b]))))
            alive = [p for p in pools if p.status != "cancelled"]
            assert len(alive) == 1 and len(alive[0].active_members) == 2
