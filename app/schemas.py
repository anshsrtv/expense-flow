"""Pydantic v2 request/response models for the expenses API."""
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["pending", "approved", "rejected"]


class ExpenseCreate(BaseModel):
    """Request body for submitting a new expense."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"description": "Lunch with client", "amount_minor": 250000, "currency": "INR"}
            ]
        }
    )

    description: str = Field(max_length=500, description="What the expense was for.")
    amount_minor: int = Field(
        gt=0,
        description="Amount in minor units of `currency` (paise for INR, cents for USD). 250000 = 2500.00.",
    )
    currency: str = Field(min_length=3, max_length=3, description="3-letter currency code, e.g. INR, USD.")


class ExpenseRead(BaseModel):
    """Response body representing a stored expense."""

    model_config = ConfigDict(
        from_attributes=True,
        json_schema_extra={
            "examples": [
                {
                    "id": 1,
                    "description": "Lunch with client",
                    "amount_minor": 250000,
                    "currency": "INR",
                    "amount_base_minor": 250000,
                    "fx_rate_micros": 1000000,
                    "status": "pending",
                    "submitted_at": "2026-08-12T09:30:00.000Z",
                    "decided_at": None,
                }
            ]
        },
    )

    id: int = Field(description="Unique expense id.")
    description: str = Field(description="What the expense was for.")
    amount_minor: int = Field(description="Original claimed amount, in minor units of `currency`.")
    currency: str = Field(description="3-letter currency code the expense was submitted in.")
    amount_base_minor: int = Field(description="Amount converted to INR (the base currency), in minor units.")
    fx_rate_micros: int = Field(description="Exchange rate used for conversion, scaled by 1,000,000.")
    status: Status = Field(description="pending, approved, or rejected.")
    submitted_at: str = Field(description="UTC timestamp when the expense was submitted.")
    decided_at: str | None = Field(description="UTC timestamp when approved/rejected, or null if still pending.")


class InsightRead(BaseModel):
    """Response body for the AI-generated spending insight."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {
                    "summary": "Spending is dominated by a small number of large claims.",
                    "bullets": [
                        "Most expenses are under 2000 INR.",
                        "One outlier claim exceeds 10x the average.",
                        "All large claims are still pending approval.",
                    ],
                }
            ]
        }
    )

    summary: str = Field(description="One-sentence summary of overall spending.")
    bullets: list[str] = Field(description="Exactly three supporting observations.")


class HealthRead(BaseModel):
    """Response body for the health check."""

    model_config = ConfigDict(json_schema_extra={"examples": [{"status": "ok", "expense_count": 42}]})

    status: Literal["ok"] = Field(description="Always 'ok' if the service is up.")
    expense_count: int = Field(description="Total number of expenses currently stored.")


class ErrorDetail(BaseModel):
    """Response body for error responses."""

    model_config = ConfigDict(json_schema_extra={"examples": [{"detail": "expense 999 not found"}]})

    detail: str = Field(description="Human-readable explanation of the error.")
