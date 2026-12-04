from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base

TS = DateTime(timezone=True)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(15))
    anon_id: Mapped[str | None] = mapped_column(String(64), index=True)  # links pre-login visits to the account
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    onboarded_at: Mapped[datetime | None] = mapped_column(TS)


class Pool(Base):
    """A cab being filled. A person who posts a trip nobody matches yet is a pool of one."""
    __tablename__ = "pools"
    id: Mapped[int] = mapped_column(primary_key=True)
    place_id: Mapped[str] = mapped_column(String(16))
    direction: Mapped[str] = mapped_column(String(16))  # from_campus | to_campus
    window_start: Mapped[datetime] = mapped_column(TS)  # intersection of every member's window
    window_end: Mapped[datetime] = mapped_column(TS)
    capacity: Mapped[int] = mapped_column(Integer, default=4)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | full | cancelled
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())

    members: Mapped[list["PoolMember"]] = relationship(back_populates="pool", order_by="PoolMember.joined_at")

    __table_args__ = (Index("ix_pools_route_time", "place_id", "direction", "status", "window_start"),)

    @property
    def active_members(self) -> list["PoolMember"]:
        return [m for m in self.members if m.left_at is None]

    @property
    def seats_taken(self) -> int:
        return sum(m.seats for m in self.active_members)


class PoolMember(Base):
    __tablename__ = "pool_members"
    id: Mapped[int] = mapped_column(primary_key=True)
    pool_id: Mapped[int] = mapped_column(ForeignKey("pools.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    seats: Mapped[int] = mapped_column(Integer, default=1)
    earliest: Mapped[datetime] = mapped_column(TS)  # this member's own acceptable window
    latest: Mapped[datetime] = mapped_column(TS)
    joined_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    left_at: Mapped[datetime | None] = mapped_column(TS)
    happened: Mapped[bool | None] = mapped_column(Boolean)  # member's answer to "did this trip happen?"
    confirmed_at: Mapped[datetime | None] = mapped_column(TS)

    pool: Mapped[Pool] = relationship(back_populates="members")
    user: Mapped[User] = relationship()

    __table_args__ = (
        # A person can hold only one active seat booking per pool; the database enforces it.
        Index("uq_active_member", "pool_id", "user_id", unique=True, postgresql_where=text("left_at IS NULL")),
    )


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    kind: Mapped[str] = mapped_column(String(32))
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text, default="")
    pool_id: Mapped[int | None] = mapped_column(ForeignKey("pools.id"))
    created_at: Mapped[datetime] = mapped_column(TS, server_default=func.now())
    read_at: Mapped[datetime | None] = mapped_column(TS)


class Event(Base):
    """Product analytics events. Top-of-funnel steps that leave no row elsewhere live here."""
    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[datetime] = mapped_column(TS, server_default=func.now(), index=True)
    name: Mapped[str] = mapped_column(String(48), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    anon_id: Mapped[str | None] = mapped_column(String(64), index=True)
    props: Mapped[dict] = mapped_column(JSONB, default=dict)


class Exposure(Base):
    """First time a visitor was shown an experiment variant."""
    __tablename__ = "exposures"
    id: Mapped[int] = mapped_column(primary_key=True)
    experiment: Mapped[str] = mapped_column(String(48))
    subject: Mapped[str] = mapped_column(String(64))  # anon_id
    variant: Mapped[str] = mapped_column(String(32))
    ts: Mapped[datetime] = mapped_column(TS, server_default=func.now())

    __table_args__ = (UniqueConstraint("experiment", "subject", name="uq_exposure"),)
