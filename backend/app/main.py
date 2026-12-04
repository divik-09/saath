import logging
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select, text, update
from sqlalchemy.orm import Session

from . import analytics, auth, services
from .config import get_settings
from .db import get_db
from .experiments import EXPERIMENTS, expose
from .matching import Window
from .models import Notification, User
from .places import CAB_CAPACITY, CAMPUS, public_places
from .schemas import ConfirmIn, DevLoginIn, EventIn, ExposeIn, GoogleLoginIn, JoinIn, ProfileIn, TripIn, WindowIn

logging.basicConfig(level=logging.INFO)
settings = get_settings()
if settings.is_prod and settings.secret_key == "change-me-in-production":
    raise RuntimeError("Set SECRET_KEY to a long random value before running with ENV=prod")
app = FastAPI(title=settings.app_name, docs_url=None if settings.is_prod else "/api/docs", redoc_url=None)


@app.exception_handler(services.PoolError)
def pool_error(_: Request, exc: services.PoolError):
    return JSONResponse({"detail": exc.detail}, status_code=exc.status)


def me_payload(user: User) -> dict:
    return {"id": user.id, "email": user.email, "name": user.name, "phone": user.phone,
            "onboarded": user.onboarded_at is not None, "is_admin": auth.is_admin(user)}


def _start_session(db: Session, response: Response, email: str, name: str, anon_id: str | None) -> dict:
    email = email.strip().lower()
    if not auth.email_allowed(email):
        allowed = ", ".join(sorted(settings.allowed_domains))
        raise HTTPException(403, f"Use your campus email (@{allowed}) to sign in")
    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        user = User(email=email, name=name.strip()[:120] or email.split("@")[0], anon_id=anon_id)
        db.add(user)
        db.flush()
        services.log_event(db, "signup", user.id, anon_id)
    db.commit()
    response.set_cookie(
        auth.COOKIE, auth.create_session_token(user.id), max_age=auth.SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=settings.is_prod, path="/",
    )
    return me_payload(user)


# ---------- config and auth ----------

@app.get("/healthz")
def healthz(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))
    return {"ok": True}


@app.get("/api/config")
def config():
    return {"app_name": settings.app_name, "campus": CAMPUS, "places": public_places(),
            "capacity": CAB_CAPACITY, "google_client_id": settings.google_client_id,
            "dev_login": settings.dev_login and not settings.is_prod,
            "allowed_domains": sorted(settings.allowed_domains)}


@app.post("/api/auth/google")
def login_google(body: GoogleLoginIn, response: Response, db: Session = Depends(get_db)):
    if not settings.google_client_id:
        raise HTTPException(503, "Google sign-in is not configured")
    try:
        info = auth.verify_google_credential(body.credential)
    except Exception:
        raise HTTPException(401, "Google sign-in failed. Try again.")
    return _start_session(db, response, info["email"], info["name"], body.anon_id)


@app.post("/api/auth/dev")
def login_dev(body: DevLoginIn, response: Response, db: Session = Depends(get_db)):
    if not settings.dev_login or settings.is_prod:
        raise HTTPException(404, "Not found")
    return _start_session(db, response, body.email, body.name, body.anon_id)


@app.post("/api/auth/logout")
def logout(response: Response):
    response.delete_cookie(auth.COOKIE, path="/")
    return {"ok": True}


@app.get("/api/me")
def me(user: User = Depends(auth.current_user)):
    return me_payload(user)


@app.patch("/api/me")
def update_me(body: ProfileIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    user = db.merge(user)
    user.name, user.phone = body.name.strip(), body.phone
    if user.onboarded_at is None:
        user.onboarded_at = datetime.now(timezone.utc)
        services.log_event(db, "onboarded", user.id)
    db.commit()
    return me_payload(user)


# ---------- trips ----------

@app.get("/api/board")
def board(user: User | None = Depends(auth.optional_user), db: Session = Depends(get_db)):
    """Upcoming cabs with free seats. Visitors who are not signed in see no names."""
    viewer = user.id if user else None
    return [services.serialize_pool(p, viewer, names=user is not None) for p in services.board(db)]


@app.post("/api/search")
def search(body: TripIn, user: User = Depends(auth.onboarded_user), db: Session = Depends(get_db)):
    found = services.find_candidates(db, user.id, body.place_id, body.direction, Window(body.earliest, body.latest), body.seats)
    services.log_event(db, "search", user.id, place_id=body.place_id, direction=body.direction,
                       matches=len(found["matches"]), near=len(found["near"]))
    db.commit()
    return found


@app.post("/api/pools", status_code=201)
def post_trip(body: TripIn, user: User = Depends(auth.onboarded_user), db: Session = Depends(get_db)):
    pool = services.create_pool(db, user, body.place_id, body.direction, Window(body.earliest, body.latest), body.seats, body.note)
    return services.serialize_pool(pool, user.id)


@app.get("/api/pools/mine")
def mine(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return [services.serialize_pool(p, user.id) for p in services.my_pools(db, user.id)]


@app.get("/api/pools/{pool_id}")
def pool_detail(pool_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return services.serialize_pool(services.get_pool(db, pool_id), user.id)


@app.post("/api/pools/{pool_id}/join")
def join(pool_id: int, body: JoinIn, user: User = Depends(auth.onboarded_user), db: Session = Depends(get_db)):
    pool = services.join_pool(db, user, pool_id, Window(body.earliest, body.latest), body.seats)
    return services.serialize_pool(pool, user.id)


@app.post("/api/pools/{pool_id}/leave")
def leave(pool_id: int, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    services.leave_pool(db, user, pool_id)
    return {"ok": True}


@app.patch("/api/pools/{pool_id}/window")
def change_window(pool_id: int, body: WindowIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    return services.serialize_pool(services.change_window(db, user, pool_id, Window(body.earliest, body.latest)), user.id)


@app.post("/api/pools/{pool_id}/confirm")
def confirm(pool_id: int, body: ConfirmIn, user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    services.confirm_trip(db, user, pool_id, body.happened)
    return {"ok": True}


# ---------- notifications ----------

@app.get("/api/notifications")
def notifications(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.created_at.desc()).limit(50)).all()
    return {"unread": sum(1 for n in rows if n.read_at is None),
            "items": [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "pool_id": n.pool_id,
                       "created_at": n.created_at, "read": n.read_at is not None} for n in rows]}


@app.post("/api/notifications/read")
def mark_read(user: User = Depends(auth.current_user), db: Session = Depends(get_db)):
    db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
               .values(read_at=datetime.now(timezone.utc)))
    db.commit()
    return {"ok": True}


# ---------- analytics and experiments ----------

@app.post("/api/events", status_code=202)
def track(body: EventIn, user: User | None = Depends(auth.optional_user), db: Session = Depends(get_db)):
    services.log_event(db, body.name, user.id if user else None, body.anon_id, **body.props)
    db.commit()
    return {"ok": True}


@app.post("/api/experiments/expose")
def experiment(body: ExposeIn, db: Session = Depends(get_db)):
    if body.experiment not in EXPERIMENTS:
        raise HTTPException(404, "Unknown experiment")
    return {"variant": expose(db, body.experiment, body.anon_id)}


@app.get("/api/admin/metrics")
def metrics(_: User = Depends(auth.admin_user), db: Session = Depends(get_db)):
    return analytics.all_metrics(db)


# ---------- the built frontend (production) ----------

DIST = Path(settings.frontend_dist).resolve()
if (DIST / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        if path.startswith("api/"):
            raise HTTPException(404, "Not found")
        file = (DIST / path).resolve()
        if path and file.is_file() and DIST in file.parents:
            return FileResponse(file)
        return FileResponse(DIST / "index.html")
