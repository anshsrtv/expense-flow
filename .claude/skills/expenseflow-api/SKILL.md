---
name: expenseflow-api
description: House conventions for the ExpenseFlow API. Use whenever I ask to add,
change, or review an endpoint, model, schema, or database code in this project.
---
# ExpenseFlow conventions
Apply these to every change, without being asked.
## Layout
app/main.py (FastAPI app), app/db.py (engine, SessionLocal, Base, get_db, init_db),
app/models.py (ORM), app/schemas.py (pydantic v2), app/routes.py (one APIRouter).
Never create new top-level files unless I ask.
## Money
Store money as integer minor units (paise). Never float. Base currency is INR.
Every expense carries amount_minor and amount_base_minor.
## Data rules
status is one of pending, approved, rejected, and defaults to pending.
created_at is set automatically. Reject negative amounts. Cap description at 500 chars.
Currency is a 3-letter code.
## Code style
Type hints on every function. A one-line docstring on every endpoint.
All DB access goes through the get_db dependency.
Read secrets from environment variables via python-dotenv. Never hardcode a key.
## Always
Show me the diff before applying, one file at a time.