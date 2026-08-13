"""SQLAlchemy ORM model for the expenses table."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


def _now_iso() -> str:
    """Return the current UTC time as an ISO-8601 string with millisecond precision."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


class Expense(Base):
    """One submitted expense and its approval state."""

    __tablename__ = "expenses"
    __table_args__ = (
        CheckConstraint("amount_minor > 0", name="ck_expenses_amount_minor_positive"),
        CheckConstraint("length(currency) = 3", name="ck_expenses_currency_length"),
        CheckConstraint("amount_base_minor > 0", name="ck_expenses_amount_base_minor_positive"),
        CheckConstraint("fx_rate_micros > 0", name="ck_expenses_fx_rate_micros_positive"),
        CheckConstraint("status IN ('pending', 'approved', 'rejected')", name="ck_expenses_status_valid"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    amount_minor: Mapped[int] = mapped_column(nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    amount_base_minor: Mapped[int] = mapped_column(nullable=False)
    fx_rate_micros: Mapped[int] = mapped_column(nullable=False)
    status: Mapped[str] = mapped_column(String(10), nullable=False, default="pending")
    submitted_at: Mapped[str] = mapped_column(String(30), nullable=False, default=_now_iso)
    decided_at: Mapped[str | None] = mapped_column(String(30), nullable=True, default=None)
