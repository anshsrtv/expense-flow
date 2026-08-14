"""API routes for submitting and deciding expenses."""
from fastapi import APIRouter, Depends, HTTPException, Path
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.db import get_db
from app.insights import generate_insight
from app.models import Expense, _now_iso
from app.schemas import ErrorDetail, ExpenseCreate, ExpenseRead, HealthRead, InsightRead, Status

router = APIRouter()

# No real FX conversion yet: every currency uses the identity rate, so
# amount_base_minor always equals amount_minor.
_IDENTITY_FX_RATE_MICROS = 1_000_000

_VALIDATION_ERROR_RESPONSE = {
    "description": "Request failed validation, e.g. a non-positive amount or a currency code that isn't 3 letters.",
}
_NOT_FOUND_RESPONSE = {"model": ErrorDetail, "description": "No expense exists with that id."}
_ALREADY_DECIDED_RESPONSE = {"model": ErrorDetail, "description": "The expense was already approved or rejected."}


@router.post(
    "/expenses",
    response_model=ExpenseRead,
    status_code=201,
    tags=["Expenses"],
    summary="Submit an expense",
    description="Submit a new expense claim. It is recorded as 'pending' until an approver decides it.",
    responses={422: _VALIDATION_ERROR_RESPONSE},
)
def create_expense(payload: ExpenseCreate, db: Session = Depends(get_db)) -> Expense:
    """Submit a new expense as pending."""
    # TODO: for non-INR currencies, resolve the real rate via the external FX
    # API (httpx) and use it to compute amount_base_minor and fx_rate_micros
    # instead of this identity passthrough.
    expense = Expense(
        description=payload.description,
        amount_minor=payload.amount_minor,
        currency=payload.currency.upper(),
        amount_base_minor=payload.amount_minor,
        fx_rate_micros=_IDENTITY_FX_RATE_MICROS,
    )
    db.add(expense)
    db.commit()
    db.refresh(expense)
    return expense


@router.get(
    "/expenses",
    response_model=list[ExpenseRead],
    tags=["Expenses"],
    summary="List expenses",
    description="List all expenses, optionally filtered to only pending, approved, or rejected ones.",
)
def list_expenses(status: Status | None = None, db: Session = Depends(get_db)) -> list[Expense]:
    """List expenses, optionally filtered by status."""
    query = db.query(Expense)
    if status is not None:
        query = query.filter(Expense.status == status)
    return query.order_by(Expense.id).all()


@router.get(
    "/expenses/recent/{limit}",
    response_model=list[ExpenseRead],
    tags=["Expenses"],
    summary="List recent expenses",
    description="List the most recently submitted expenses, newest first, capped at `limit`.",
)
def list_recent_expenses(
    limit: int = Path(gt=0, le=500, description="Maximum number of expenses to return."),
    db: Session = Depends(get_db),
) -> list[Expense]:
    """List the `limit` most recently submitted expenses, newest first."""
    return db.query(Expense).order_by(Expense.id.desc()).limit(limit).all()


@router.get(
    "/expenses/{expense_id}",
    response_model=ExpenseRead,
    tags=["Expenses"],
    summary="Get an expense",
    description="Fetch a single expense by its id.",
    responses={404: _NOT_FOUND_RESPONSE},
)
def get_expense(expense_id: int, db: Session = Depends(get_db)) -> Expense:
    """Fetch a single expense by id."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail=f"expense {expense_id} not found")
    return expense


def _decide(expense_id: int, new_status: Status, db: Session) -> Expense:
    """Transition a pending expense to approved/rejected; 409 if already decided."""
    expense = db.get(Expense, expense_id)
    if expense is None:
        raise HTTPException(status_code=404, detail=f"expense {expense_id} not found")

    result = db.execute(
        update(Expense)
        .where(Expense.id == expense_id, Expense.status == "pending")
        .values(status=new_status, decided_at=_now_iso())
    )
    db.commit()

    if result.rowcount == 0:
        db.refresh(expense)
        raise HTTPException(
            status_code=409, detail=f"expense {expense_id} is already {expense.status}"
        )

    db.refresh(expense)
    return expense


@router.post(
    "/expenses/{expense_id}/approve",
    response_model=ExpenseRead,
    tags=["Approvals"],
    summary="Approve an expense",
    description="Approve a pending expense. Fails if the expense doesn't exist or was already decided.",
    responses={404: _NOT_FOUND_RESPONSE, 409: _ALREADY_DECIDED_RESPONSE},
)
def approve_expense(expense_id: int, db: Session = Depends(get_db)) -> Expense:
    """Approve a pending expense; 404 if missing, 409 if already decided."""
    return _decide(expense_id, "approved", db)


@router.post(
    "/expenses/{expense_id}/reject",
    response_model=ExpenseRead,
    tags=["Approvals"],
    summary="Reject an expense",
    description="Reject a pending expense. Fails if the expense doesn't exist or was already decided.",
    responses={404: _NOT_FOUND_RESPONSE, 409: _ALREADY_DECIDED_RESPONSE},
)
def reject_expense(expense_id: int, db: Session = Depends(get_db)) -> Expense:
    """Reject a pending expense; 404 if missing, 409 if already decided."""
    return _decide(expense_id, "rejected", db)


@router.get(
    "/reports/insights",
    response_model=InsightRead,
    tags=["Reports"],
    summary="Get a spending insight",
    description="Generate a short AI-written summary of spending patterns across all recorded expenses.",
)
def get_spending_insight(db: Session = Depends(get_db)) -> dict:
    """Generate an AI-written insight summarizing all expenses."""
    expenses = db.query(Expense).order_by(Expense.id).all()
    expense_dicts = [ExpenseRead.model_validate(e).model_dump() for e in expenses]
    return generate_insight(expense_dicts)


@router.get(
    "/health",
    response_model=HealthRead,
    tags=["Health"],
    summary="Check service health",
    description="Basic liveness check. Returns 'ok' plus how many expenses are currently stored.",
)
def get_health(db: Session = Depends(get_db)) -> dict:
    """Report service status and the total number of stored expenses."""
    return {"status": "ok", "expense_count": db.query(Expense).count()}
