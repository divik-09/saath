"""Fill a LOCAL database with made-up riders and trips so the app is not empty while you develop.

Never run this against the real database: demo rows would pollute every metric on the
dashboard, and those metrics are what you will quote. The script refuses to run when ENV=prod.

    python -m scripts.seed_demo
"""
import random
from datetime import datetime, timedelta, timezone

from app.config import get_settings
from app.db import SessionLocal
from app.matching import Window
from app.models import User
from app.services import PoolError, create_pool, find_candidates, join_pool

NAMES = ["Aarav Shah", "Diya Nair", "Kabir Rao", "Meera Iyer", "Rohan Das", "Sana Khan", "Tara Menon",
         "Vivaan Joshi", "Zoya Fernandes", "Ishaan Gupta", "Anika Pillai", "Neil D'Souza"]


def main() -> None:
    settings = get_settings()
    if settings.is_prod:
        raise SystemExit("Refusing to seed demo data when ENV=prod.")
    random.seed(7)
    domain = next(iter(settings.allowed_domains), "example.com")
    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist).replace(hour=0, minute=0, second=0, microsecond=0)  # midnight today, India time
    with SessionLocal() as db:
        users = []
        for i, name in enumerate(NAMES):
            user = User(email=f"demo{i}@{domain}", name=name, phone=f"9198{i:08d}", onboarded_at=datetime.now(timezone.utc))
            db.add(user)
            users.append(user)
        db.commit()
        for user in users:
            place = random.choice(["goi", "goi", "goi", "gox", "mao"])
            start = now + timedelta(days=random.randint(1, 4), hours=random.choice([6, 9, 13, 16, 19]))
            win = Window(start, start + timedelta(hours=random.choice([1, 2, 3])))
            try:
                found = find_candidates(db, user.id, place, "from_campus", win, 1)
                if found["matches"]:
                    join_pool(db, user, found["matches"][0]["id"], win, 1)
                else:
                    create_pool(db, user, place, "from_campus", win, 1, None)
            except PoolError:
                db.rollback()
    print(f"Seeded {len(NAMES)} demo riders. Sign in with DEV_LOGIN as demo0@{domain} to look around.")


if __name__ == "__main__":
    main()
