"""A/B testing: deterministic assignment, logged once per visitor.

To run a new test: add it to EXPERIMENTS, read the variant in the frontend with
useExperiment("key"), and the admin dashboard picks it up automatically.
"""
import hashlib

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from .models import Exposure

EXPERIMENTS: dict[str, list[str]] = {
    # control: explain the product, then ask to sign in.
    # preview: show the live board of upcoming trips before asking to sign in.
    "landing_preview": ["control", "preview"],
}


def assign(experiment: str, subject: str) -> str:
    """Same visitor always gets the same variant; split is even across visitors."""
    variants = EXPERIMENTS[experiment]
    digest = hashlib.sha256(f"{experiment}:{subject}".encode()).digest()
    return variants[int.from_bytes(digest[:8], "big") % len(variants)]


def expose(db: Session, experiment: str, subject: str) -> str:
    variant = assign(experiment, subject)
    stmt = insert(Exposure).values(experiment=experiment, subject=subject, variant=variant)
    db.execute(stmt.on_conflict_do_nothing(constraint="uq_exposure"))
    db.commit()
    return variant
