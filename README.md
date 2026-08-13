# ExpenseFlow

A small expense submission and approval API. This is a proof of concept, not a
production service. One user journey: submit an expense, normalise it to a
base currency, then approve or reject it.

## Stack

- Python, FastAPI, Uvicorn
- SQLAlchemy ORM on SQLite (`expenseflow.db`)
- pydantic v2 for request/response models
- pytest for tests

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn sqlalchemy httpx "pydantic>=2" pytest python-dotenv
```

## Run

```bash
python -m uvicorn app.main:app --reload
```

The `expenses` table is created automatically on startup. Swagger docs are at
`http://127.0.0.1:8000/docs`.

## Test

```bash
python -m pytest -q
```

## Endpoints

| Method | Path                        | Description                                    |
|--------|-----------------------------|-------------------------------------------------|
| POST   | `/expenses`                 | Submit a new expense (`status: pending`)        |
| GET    | `/expenses`                 | List expenses, optionally filtered by `?status=`|
| GET    | `/expenses/{id}`            | Fetch one expense (404 if missing)              |
| POST   | `/expenses/{id}/approve`    | Approve a pending expense (409 if already decided) |
| POST   | `/expenses/{id}/reject`     | Reject a pending expense (409 if already decided)  |

`POST /expenses` body: `{"description": str, "amount_minor": int (>0), "currency": str (3 letters)}`.

## Money handling

Amounts are stored as integers in minor units (paise/cents), never floats.
Base currency is INR; every expense also carries `amount_base_minor`.

**Current limitation:** FX conversion is stubbed. `amount_base_minor` is set
equal to `amount_minor` and `fx_rate_micros` is fixed at the identity value
(`1_000_000`) regardless of submitted currency — see the `TODO` in
`app/routes.py::create_expense` for where the real conversion (via an external
FX API over `httpx`) belongs.

## Layout

```
app/main.py     FastAPI app, startup schema init, router registration
app/db.py       engine, session factory, Base, get_db dependency, init_db
app/models.py   Expense ORM model
app/schemas.py  pydantic request/response models
app/routes.py   API endpoints
```

See `docs/ARCHITECTURE.md` for the full schema, endpoint contracts, and edge
case decisions, and `CLAUDE.md` for project conventions.

## Known gaps

- No automated tests yet (`tests/` doesn't exist).
- FX conversion is stubbed (see above).
- `CLAUDE.md` specifies Python 3.12; the current `.venv` is 3.10.12.
