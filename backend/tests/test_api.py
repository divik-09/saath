from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import login, trip


def test_only_campus_emails_can_sign_in():
    r = TestClient(app).post("/api/auth/dev", json={"email": "someone@gmail.com", "name": "X"})
    assert r.status_code == 403
    assert "campus email" in r.json()["detail"]


def test_google_login_checks_domain_and_creates_user(monkeypatch):
    from app import auth
    monkeypatch.setattr(auth, "verify_google_credential", lambda cred: {"email": "Asha@goa.bits-pilani.ac.in", "name": "Asha"})
    c = TestClient(app)
    r = c.post("/api/auth/google", json={"credential": "token"})
    assert r.status_code == 200 and r.json()["email"] == "asha@goa.bits-pilani.ac.in"
    assert c.get("/api/me").json()["onboarded"] is False

    monkeypatch.setattr(auth, "verify_google_credential", lambda cred: {"email": "x@evil.com", "name": "X"})
    assert TestClient(app).post("/api/auth/google", json={"credential": "t"}).status_code == 403

    def bad(cred):
        raise ValueError("bad signature")
    monkeypatch.setattr(auth, "verify_google_credential", bad)
    assert TestClient(app).post("/api/auth/google", json={"credential": "t"}).status_code == 401


def test_must_be_signed_in_and_onboarded():
    assert TestClient(app).get("/api/me").status_code == 401
    c = login("Newbie", onboard=False)
    assert c.post("/api/search", json=trip()).status_code == 403
    assert c.patch("/api/me", json={"name": "Newbie", "phone": "12345"}).status_code == 422
    r = c.patch("/api/me", json={"name": "Newbie", "phone": "+91 98765 43210"})
    assert r.json()["phone"] == "919876543210" and r.json()["onboarded"] is True


def test_trip_validation():
    c = login("Val")
    assert c.post("/api/pools", json=trip(0, 0.1)).status_code == 422       # window too short
    assert c.post("/api/pools", json=trip(0, 12)).status_code == 422        # window too long
    assert c.post("/api/pools", json=trip(place="mars")).status_code == 422
    past = trip(); past["earliest"], past["latest"] = "2020-01-01T10:00:00+05:30", "2020-01-01T11:00:00+05:30"
    assert c.post("/api/pools", json=past).status_code == 422


def test_post_search_join_full_flow():
    asha, ben, chitra, dev, esha = (login(n) for n in ["Asha", "Ben", "Chitra", "Dev", "Esha"])

    # Asha posts; nobody to match yet.
    assert asha.post("/api/search", json=trip(0, 2)).json() == {"matches": [], "near": []}
    pool = asha.post("/api/pools", json=trip(0, 2, note="2 bags")).json()
    assert pool["seats_taken"] == 1 and pool["status"] == "open" and pool["is_member"]
    assert asha.post("/api/pools", json=trip(1, 3)).status_code == 409      # no duplicate trip

    # Ben overlaps by an hour: a match. Phone numbers are hidden until he joins.
    found = ben.post("/api/search", json=trip(1, 3)).json()
    assert [p["id"] for p in found["matches"]] == [pool["id"]]
    assert found["matches"][0]["shared_minutes"] == 60
    assert found["matches"][0]["members"][0] == {"user_id": 1, "name": "Asha", "seats": 1, "phone": None,
                                                 "earliest": None, "latest": None, "happened": None}
    joined = ben.post(f"/api/pools/{pool['id']}/join", json={"earliest": trip(1, 3)["earliest"], "latest": trip(1, 3)["latest"]}).json()
    assert joined["seats_taken"] == 2
    assert joined["window_start"] == trip(1, 3)["earliest"]   # window shrinks to the shared hour
    assert all(m["phone"] for m in joined["members"])
    assert ben.post(f"/api/pools/{pool['id']}/join", json={"earliest": trip(1, 3)["earliest"], "latest": trip(1, 3)["latest"]}).status_code == 409

    # Asha is told.
    notes = asha.get("/api/notifications").json()
    assert notes["unread"] == 1 and "Ben joined your cab" in notes["items"][0]["title"]
    asha.post("/api/notifications/read")
    assert asha.get("/api/notifications").json()["unread"] == 0

    # Chitra's window misses by 30 minutes: shown as a near miss with a hint, and joining is refused.
    found = chitra.post("/api/search", json=trip(2.5, 3.5)).json()
    assert found["matches"] == [] and "sooner" in found["near"][0]["hint"]
    w = trip(2.5, 3.5)
    assert chitra.post(f"/api/pools/{pool['id']}/join", json={"earliest": w["earliest"], "latest": w["latest"]}).status_code == 409

    # Dev takes two seats: the cab is full and disappears from search and the board.
    w = trip(1, 2)
    full = dev.post(f"/api/pools/{pool['id']}/join", json={"earliest": w["earliest"], "latest": w["latest"], "seats": 2}).json()
    assert full["status"] == "full" and full["seats_left"] == 0 and full["per_head_now"] == 125
    assert esha.post("/api/search", json=trip(1, 2)).json()["matches"] == []
    assert esha.post(f"/api/pools/{pool['id']}/join", json={"earliest": w["earliest"], "latest": w["latest"]}).status_code == 409
    assert esha.get("/api/board").json() == []

    # Dev leaves: seats reopen, the others are told.
    assert dev.post(f"/api/pools/{pool['id']}/leave").status_code == 200
    reopened = asha.get(f"/api/pools/{pool['id']}").json()
    assert reopened["status"] == "open" and reopened["seats_left"] == 2
    assert "Dev left your cab" in asha.get("/api/notifications").json()["items"][0]["title"]
    assert [p["id"] for p in ben.get("/api/pools/mine").json()] == [pool["id"]]


def test_board_hides_names_from_visitors():
    login("Asha").post("/api/pools", json=trip())
    public = TestClient(app).get("/api/board").json()
    assert len(public) == 1 and "members" not in public[0]
    assert login("Ben").get("/api/board").json()[0]["members"][0]["name"] == "Asha"


def test_solo_rider_is_notified_and_pools_merge_on_join():
    asha, ben = login("Asha"), login("Ben")
    a = asha.post("/api/pools", json=trip(0, 1)).json()
    # Ben posts his own trip 30 minutes after Asha's window: a near miss, so Asha gets a nudge.
    b = ben.post("/api/pools", json=trip(1.5, 2.5)).json()
    note = asha.get("/api/notifications").json()["items"][0]
    assert note["kind"] == "new_match" and note["pool_id"] == b["id"]

    # Asha widens her window, then joins Ben's cab. Her own solo trip is merged away.
    w = trip(0, 2.5)
    assert asha.patch(f"/api/pools/{a['id']}/window", json={"earliest": w["earliest"], "latest": w["latest"]}).status_code == 200
    joined = asha.post(f"/api/pools/{b['id']}/join", json={"earliest": w["earliest"], "latest": w["latest"]}).json()
    assert joined["seats_taken"] == 2
    assert [p["id"] for p in asha.get("/api/pools/mine").json()] == [b["id"]]
    assert asha.get(f"/api/pools/{a['id']}").json()["status"] == "cancelled"


def test_last_member_leaving_cancels_the_pool():
    asha = login("Asha")
    p = asha.post("/api/pools", json=trip()).json()
    asha.post(f"/api/pools/{p['id']}/leave")
    assert asha.get(f"/api/pools/{p['id']}").json()["status"] == "cancelled"
    assert asha.get("/api/pools/mine").json() == []


def test_window_change_must_keep_everyone_overlapping():
    asha, ben = login("Asha"), login("Ben")
    p = asha.post("/api/pools", json=trip(0, 2)).json()
    w = trip(1, 3)
    ben.post(f"/api/pools/{p['id']}/join", json={"earliest": w["earliest"], "latest": w["latest"]})
    bad = trip(2.5, 4)
    assert ben.patch(f"/api/pools/{p['id']}/window", json={"earliest": bad["earliest"], "latest": bad["latest"]}).status_code == 409
    ok = trip(0.5, 3)
    r = ben.patch(f"/api/pools/{p['id']}/window", json={"earliest": ok["earliest"], "latest": ok["latest"]})
    assert r.status_code == 200 and r.json()["window_start"] == ok["earliest"]


def test_cannot_confirm_before_the_trip():
    asha = login("Asha")
    p = asha.post("/api/pools", json=trip()).json()
    assert asha.post(f"/api/pools/{p['id']}/confirm", json={"happened": True}).status_code == 409


def test_experiment_assignment_is_sticky_and_roughly_even():
    from app.experiments import assign
    c = TestClient(app)
    first = c.post("/api/experiments/expose", json={"experiment": "landing_preview", "anon_id": "visitor-0001"}).json()
    again = c.post("/api/experiments/expose", json={"experiment": "landing_preview", "anon_id": "visitor-0001"}).json()
    assert first == again and first["variant"] in ("control", "preview")
    assert c.post("/api/experiments/expose", json={"experiment": "nope", "anon_id": "visitor-0001"}).status_code == 404
    share = sum(assign("landing_preview", f"v{i}") == "preview" for i in range(4000)) / 4000
    assert 0.47 < share < 0.53


def test_admin_metrics_are_admin_only():
    assert login("Asha").get("/api/admin/metrics").status_code == 403
    assert login("admin").get("/api/admin/metrics").status_code == 200
