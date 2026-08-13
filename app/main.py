"""FastAPI application entrypoint."""
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from dotenv import load_dotenv

load_dotenv()

from fastapi import FastAPI

from app.db import init_db
from app.routes import router

_DESCRIPTION = """
ExpenseFlow is a small expense submission and approval API.

**Workflow:** submit an expense → it's converted to INR (the base currency) →
an approver approves or rejects it.

All monetary amounts are in **minor units** (e.g. paise for INR, cents for
USD) to avoid floating-point rounding errors: `250000` means `2500.00 INR`.
"""

_TAGS_METADATA = [
    {"name": "Expenses", "description": "Submit new expense claims and look them up."},
    {"name": "Approvals", "description": "Approve or reject expenses that are pending."},
    {"name": "Reports", "description": "Summaries and insights across all recorded expenses."},
    {"name": "Health", "description": "Service status checks."},
]


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Create database tables on startup."""
    init_db()
    yield


app = FastAPI(
    title="ExpenseFlow API",
    description=_DESCRIPTION,
    version="0.1.0",
    lifespan=lifespan,
    openapi_tags=_TAGS_METADATA,
)
app.include_router(router)
