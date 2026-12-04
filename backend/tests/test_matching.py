from datetime import datetime, timedelta, timezone

from app.matching import Window, classify, gap_minutes, intersect, overlap_minutes, score, shift_hint

T0 = datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc)


def w(start_min: int, end_min: int) -> Window:
    return Window(T0 + timedelta(minutes=start_min), T0 + timedelta(minutes=end_min))


def test_overlap_and_gap():
    assert overlap_minutes(w(0, 60), w(30, 90)) == 30
    assert overlap_minutes(w(0, 60), w(60, 90)) == 0
    assert gap_minutes(w(0, 60), w(100, 160)) == 40
    assert gap_minutes(w(0, 60), w(30, 90)) == 0


def test_intersection_is_shared_by_everyone():
    assert intersect([w(0, 120), w(30, 90), w(60, 180)]) == w(60, 90)
    assert intersect([w(0, 60), w(60, 120)]) is None
    assert intersect([]) is None


def test_classify_match_near_none():
    assert classify(w(0, 60), 1, w(30, 90), seats_left=3) == "match"
    assert classify(w(0, 60), 1, w(50, 110), seats_left=3) == "near"    # only 10 min shared
    assert classify(w(0, 60), 1, w(120, 180), seats_left=3) == "near"   # 60 min gap
    assert classify(w(0, 60), 1, w(200, 260), seats_left=3) is None     # 140 min gap
    assert classify(w(0, 60), 2, w(30, 90), seats_left=1) is None       # not enough seats


def test_score_prefers_more_shared_time_and_fuller_cabs():
    req = w(0, 120)
    assert score(req, 1, w(0, 120), 1, 4) > score(req, 1, w(90, 210), 1, 4)
    assert score(req, 1, w(0, 120), 3, 4) > score(req, 1, w(0, 120), 1, 4)
    assert 0 <= score(req, 1, w(100, 400), 1, 4) <= 1


def test_shift_hint_direction():
    assert "sooner" in shift_hint(w(120, 180), w(0, 60))
    assert "Extend" in shift_hint(w(0, 60), w(120, 180))
