"""Matching logic. Pure functions with no database access, so they are easy to test.

Model: every rider gives a time window in which they are willing to leave. A pool's
window is the intersection of its members' windows, so any time inside it works for
everyone. A new rider can join a pool only if their window overlaps the pool's window
by at least MIN_OVERLAP_MIN, which leaves enough slack to agree on an exact time.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Literal

MIN_OVERLAP_MIN = 15   # smallest shared window that still counts as a match
NEAR_MISS_GAP_MIN = 90  # a pool this close to the rider's window is shown as "almost"


@dataclass(frozen=True)
class Window:
    start: datetime
    end: datetime

    @property
    def minutes(self) -> float:
        return (self.end - self.start).total_seconds() / 60

    @property
    def midpoint(self) -> datetime:
        return self.start + (self.end - self.start) / 2


def overlap_minutes(a: Window, b: Window) -> float:
    """Minutes both windows share. Zero if they do not overlap."""
    return max(0.0, (min(a.end, b.end) - max(a.start, b.start)).total_seconds() / 60)


def gap_minutes(a: Window, b: Window) -> float:
    """Minutes between two windows that do not overlap. Zero if they touch or overlap."""
    return max(0.0, (max(a.start, b.start) - min(a.end, b.end)).total_seconds() / 60)


def intersect(windows: Iterable[Window]) -> Window | None:
    """Window shared by all the given windows, or None if there is none."""
    windows = list(windows)
    if not windows:
        return None
    start, end = max(w.start for w in windows), min(w.end for w in windows)
    return Window(start, end) if end > start else None


def classify(request: Window, seats: int, pool: Window, seats_left: int) -> Literal["match", "near", None]:
    """match: joinable now. near: would be joinable if the rider shifted their window."""
    if seats > seats_left:
        return None
    if overlap_minutes(request, pool) >= MIN_OVERLAP_MIN:
        return "match"
    # Small overlaps (under the minimum) and small gaps are both "almost".
    if gap_minutes(request, pool) <= NEAR_MISS_GAP_MIN:
        return "near"
    return None


def score(request: Window, seats: int, pool: Window, seats_taken: int, capacity: int) -> float:
    """Rank joinable pools, 0 to 1. Higher is better.

    50% shared time (more slack, easier to agree), 30% how full the cab becomes
    (fuller is cheaper per head), 20% how close the two windows' centres are.
    """
    shared = min(overlap_minutes(request, pool), 120) / 120
    fill = min(seats_taken + seats, capacity) / capacity
    apart = abs((request.midpoint - pool.midpoint).total_seconds()) / 60
    closeness = 1 - min(apart, 180) / 180
    return round(0.5 * shared + 0.3 * fill + 0.2 * closeness, 4)


def shift_hint(request: Window, pool: Window) -> str:
    """Plain-language hint for a near miss."""
    need = MIN_OVERLAP_MIN - overlap_minutes(request, pool) + gap_minutes(request, pool)
    mins = int(-(-need // 5) * 5)  # round up to 5 minutes
    if pool.midpoint < request.midpoint:
        return f"Leaves earlier. Start your window {mins} min sooner to join."
    return f"Leaves later. Extend your window by {mins} min to join."
