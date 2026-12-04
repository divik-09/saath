"""Checks every dashboard number against a small scenario worked out by hand."""
from fastapi.testclient import TestClient
from sqlalchemy import text

from app.analytics import two_proportion_p
from app.db import engine
from app.experiments import assign
from app.main import app
from tests.conftest import login, trip


def visitor(i: int) -> str:
    return f"visitor-{i:04d}"


def test_dashboard_numbers():
    anon = TestClient(app)
    # 6 visitors see the landing page and an experiment variant; 5 of them sign in.
    for i in range(6):
        anon.post("/api/events", json={"name": "landing_view", "anon_id": visitor(i)})
        anon.post("/api/experiments/expose", json={"experiment": "landing_preview", "anon_id": visitor(i)})
    asha, ben, chitra, dev = (login(n, anon_id=visitor(i)) for i, n in enumerate(["Asha", "Ben", "Chitra", "Dev"]))
    login("Lurker", onboard=False, anon_id=visitor(4))
    admin = login("admin")   # a 6th account, no anon id

    # Trip 1 (airport): Asha posts, Ben and Chitra join -> a cab of 3.
    p1 = asha.post("/api/pools", json=trip(0, 2)).json()["id"]
    w = trip(0, 2)
    for c in (ben, chitra):
        c.post("/api/search", json=trip(0, 2))
        assert c.post(f"/api/pools/{p1}/join", json={"earliest": w["earliest"], "latest": w["latest"]}).status_code == 200
    # Trip 2 (station): Dev posts and nobody joins.
    p2 = dev.post("/api/pools", json=trip(0, 2, place="mao")).json()["id"]
    # Trip 3: Asha posts another trip on a later day (makes her a repeat rider); still upcoming.
    asha.post("/api/pools", json={**trip(0, 2, place="mao"), "earliest": trip(48, 50)["earliest"], "latest": trip(48, 50)["latest"]})

    # Move trips 1 and 2 into the past, then two riders confirm trip 1 happened.
    with engine.begin() as conn:
        conn.execute(text("UPDATE pools SET window_start = window_start - interval '5 days', "
                          "window_end = window_end - interval '5 days' WHERE id IN (:a, :b)"), {"a": p1, "b": p2})
    assert asha.post(f"/api/pools/{p1}/confirm", json={"happened": True}).status_code == 200
    assert ben.post(f"/api/pools/{p1}/confirm", json={"happened": True}).status_code == 200
    assert chitra.post(f"/api/pools/{p1}/confirm", json={"happened": False}).status_code == 200

    m = admin.get("/api/admin/metrics").json()

    funnel = {s["key"]: s["count"] for s in m["funnel"]}
    assert funnel == {"visitors": 6, "signed_up": 6, "onboarded": 5, "searched": 2,
                      "posted_or_joined": 4, "matched": 3, "completed": 2}
    assert m["funnel"][2]["of_previous"] == round(5 / 6, 4)

    t = m["trips"]
    assert t["past_person_trips"] == 4 and t["matched_person_trips"] == 3 and t["match_rate"] == 0.75
    assert t["matched_cabs"] == 1 and t["avg_group_size"] == 3.0
    assert t["estimated_rupees_saved"] == 500 * 2          # three riders, one airport fare instead of three
    assert t["riders"] == 4 and t["repeat_riders"] == 1 and t["repeat_rate"] == 0.25

    assert len(m["weekly"]) == 1
    assert m["weekly"][0]["new_users"] == 6 and m["weekly"][0]["person_trips"] == 5 and m["weekly"][0]["active_users"] == 4
    assert m["retention"][0]["size"] == 6 and m["retention"][0]["weeks"] == {"0": round(4 / 6, 4)}

    exp = m["experiments"][0]
    arms = {a["variant"]: a for a in exp["arms"]}
    expected = {v: [i for i in range(6) if assign("landing_preview", visitor(i)) == v] for v in ("control", "preview")}
    for v in ("control", "preview"):
        assert arms[v]["exposed"] == len(expected[v])
        assert arms[v]["signed_up"] == len([i for i in expected[v] if i <= 4])     # visitor 5 never signed in
        assert arms[v]["activated"] == len([i for i in expected[v] if i <= 3])     # the lurker never rode
    assert arms["control"]["exposed"] + arms["preview"]["exposed"] == 6


def test_empty_dashboard_does_not_crash():
    m = login("admin").get("/api/admin/metrics").json()
    assert m["trips"]["match_rate"] is None and m["retention"][0]["weeks"] == {}


def test_two_proportion_p_value():
    assert two_proportion_p(50, 100, 50, 100) == 1.0
    assert two_proportion_p(30, 100, 50, 100) < 0.01      # 30% vs 50% on 100 each is a real difference
    assert two_proportion_p(3, 10, 5, 10) > 0.3           # the same rates on 10 each prove nothing
    assert two_proportion_p(0, 0, 5, 10) is None
