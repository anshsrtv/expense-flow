# ExpenseFlow architecture

## Context
ExpenseFlow is a PoC expense API (per `CLAUDE.md`) with one user journey: submit an expense, convert it to the base currency (INR) on write, then approve or reject it. This document is the agreed design — schema, endpoints, file layout, and edge-case decisions — for the FastAPI/SQLAlchemy/SQLite/httpx/pydantic v2 stack.

## 1. SQLite schema — `expenses` table

```sql
CREATE TABLE expenses (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    description       TEXT    NOT NULL,
    amount_minor      INTEGER NOT NULL CHECK (amount_minor > 0),
    currency          TEXT    NOT NULL CHECK (length(currency) = 3),
    amount_base_minor INTEGER NOT NULL CHECK (amount_base_minor > 0),
    fx_rate_micros    INTEGER NOT NULL CHECK (fx_rate_micros > 0),
    status            TEXT    NOT NULL DEFAULT 'pending'
                              CHECK (status IN ('pending', 'approved', 'rejected')),
    submitted_at      TEXT    NOT NULL DEFAULT (STRFTIME('%Y-%m-%dT%H:%M:%fZ', 'now')),
    decided_at        TEXT
);
```

| Column | Type | Why it exists |
|---|---|---|
| `id` | `INTEGER PRIMARY KEY AUTOINCREMENT` | Stable surrogate key; SQLite rowid alias so lookups by id are cheapest possible. Used as the path param for approve/reject/get. |
| `description` | `TEXT NOT NULL` | Human-readable purpose of the expense. An approver needs this to make a decision; free text has no natural fixed length. |
| `amount_minor` | `INTEGER NOT NULL, CHECK > 0` | The amount **as submitted**, in the original currency's minor units (cents/paise). Integer per CLAUDE.md's "never float" rule — avoids binary floating-point drift on money. The CHECK is a DB-layer backstop behind pydantic validation; rejects zero/negative expenses. |
| `currency` | `TEXT NOT NULL, CHECK length=3` | ISO 4217 code of the currency submitted in. Needed to know what to convert *from*, and kept post-conversion so the original submission stays auditable/reproducible even though everything downstream uses the base amount. |
| `amount_base_minor` | `INTEGER NOT NULL, CHECK > 0` | The amount normalised into INR minor units, computed **at write time** (per CLAUDE.md). This is the figure approve/reject logic acts on, so decisions compare apples to apples regardless of submission currency. |
| `fx_rate_micros` | `INTEGER NOT NULL, CHECK > 0` | The exchange rate actually used, fixed-point encoded as `rate × 1,000,000` — an integer, not a float, for the same reason money is integer: reproducibility without float drift. When `currency = 'INR'` this is stored as `1_000_000` (identity) rather than special-cased away, so `amount_base_minor` is always exactly derivable from `amount_minor × fx_rate_micros`. This is the audit trail for "what rate did we use" if a converted amount is ever disputed. |
| `status` | `TEXT NOT NULL DEFAULT 'pending', CHECK IN (...)` | The approval state machine. The CHECK enforces valid values at the DB layer, not just in Python. |
| `submitted_at` | `TEXT NOT NULL`, ISO-8601 UTC | Audit trail and the sort key for listing/finding pending expenses. |
| `decided_at` | `TEXT`, nullable | ISO-8601 UTC timestamp of approval/rejection; NULL while pending. Lets us tell "not yet decided" from "decided a long time ago" and measure turnaround. |

**Considered and rejected:** a `base_currency` column. Base currency is a single global constant (INR, per CLAUDE.md), not a per-row fact — storing it on every row would be designing for a hypothetical future multi-base-currency system that isn't part of this brief.

**Open assumption to confirm before implementation:** all currencies are treated as having 2 decimal places (matches USD/EUR/INR). Zero-decimal currencies (JPY) or 3-decimal currencies (KWD) are not specially handled — see edge case 2 below.

## 2. Endpoints

| Method | Path | Request body | Response |
|---|---|---|---|
| `POST` | `/expenses` | `{"description": str, "amount_minor": int (>0), "currency": str (3 letters)}` | `201` → full expense object (below), `status: "pending"` |
| `GET` | `/expenses` | — | `200` → `list[expense object]`, optionally filterable by `?status=pending` |
| `GET` | `/expenses/{expense_id}` | — | `200` → expense object, or `404` if id doesn't exist |
| `POST` | `/expenses/{expense_id}/approve` | none | `200` → expense object with `status: "approved"`, `decided_at` set; `404` if missing; `409` if not currently `pending` |
| `POST` | `/expenses/{expense_id}/reject` | none | `200` → expense object with `status: "rejected"`, `decided_at` set; `404` if missing; `409` if not currently `pending` |

Expense object (response shape, all endpoints):
```json
{
  "id": 1,
  "description": "Taxi to airport",
  "amount_minor": 4200,
  "currency": "USD",
  "amount_base_minor": 350000,
  "fx_rate_micros": 83333333,
  "status": "pending",
  "submitted_at": "2026-08-11T10:00:00.000Z",
  "decided_at": null
}
```

`POST /expenses` is the only write path that touches FX: if `currency == "INR"`, `fx_rate_micros = 1_000_000` and no external call happens; otherwise it calls the external FX API via `httpx` to get a rate, then computes `amount_base_minor`.

**Write ordering (ties to edge case 1 below):** the FX rate must be resolved before any database write. `POST /expenses` never inserts a row and then fixes it up — it resolves `fx_rate_micros` first (identity `1_000_000` for INR, external call otherwise), computes `amount_base_minor`, and only then opens the insert transaction. If FX resolution fails, the handler returns before any `session.add()`/`commit()` — no row is created, so there is never an expense with a missing/zero/stale `amount_base_minor`. The client sees a `502`/`503` and must resubmit.

**State machine (ties to edge case 3 below):** `pending` is the only mutable state; `approved` and `rejected` are terminal. This means approving an *already-approved* expense is rejected exactly like approving an already-rejected one — both fail the `WHERE status='pending'` guard and return `409`, body including the current `status` (e.g. `{"detail": "expense 5 is already approved"}`) so the client doesn't need a follow-up `GET`. Re-approval is deliberately not treated as an idempotent no-op: a decision is a financial record, and there's no undo/reversal endpoint in the brief, so blurring "approved once" vs. "reapproved" isn't worth the convenience.

## 3. File layout

Sticking to the layout CLAUDE.md already fixes — no new files:

- **`app/db.py`** — SQLAlchemy `engine` (from `DATABASE_URL` env var via `python-dotenv`, default `sqlite:///expenseflow.db`), `SessionLocal`, declarative `Base`, and a `get_db()` FastAPI dependency that yields a session and closes it.
- **`app/models.py`** — the `Expense` ORM class mapping 1:1 to the `expenses` table above.
- **`app/schemas.py`** — pydantic v2 models: `ExpenseCreate` (request: `description`, `amount_minor`, `currency`, with field validation — `amount_minor > 0`, `currency` length 3), `ExpenseRead` (response, mirrors the table), and a `Status` literal/enum (`pending`/`approved`/`rejected`).
- **`app/routes.py`** — `APIRouter` with the five handlers above, each with type hints and a docstring. Also owns the small FX-conversion helper (e.g. a module-private `_get_fx_rate_micros(currency: str) -> int`) that wraps the `httpx` call — kept here rather than a new `services.py` file since CLAUDE.md's layout doesn't include one.
- **`app/main.py`** — creates the `FastAPI()` app, calls `load_dotenv()` before anything reads env vars, runs `Base.metadata.create_all(bind=engine)` on startup, and `include_router()`s `routes.router`.

## 4. Top three edge cases

1. **External FX API is slow, down, or returns garbage.** Only non-INR submissions call it, so the common/base-currency path has zero external dependency. For everything else: wrap the `httpx` call with an explicit timeout and catch `httpx.HTTPError`/timeout explicitly, translating failure into a `502`/`503` response — never let a hung or failing FX call silently default to a made-up rate or crash the request. Because FX resolution happens strictly before the insert (see the write-ordering note above), `amount_base_minor` is never left null, zero, or stale: the submission either fully succeeds with a correct value or no row is written at all.

2. **Rounding when converting between currencies, especially ones with different minor-unit exponents** (e.g. JPY has 0 decimal places, most others have 2). Handled by: storing the rate as a fixed-point integer (`fx_rate_micros`) instead of a float, and computing `amount_base_minor` with a single explicit round-half-up step at the end of one integer expression — never chaining multiple float operations that could compound rounding error. The 2-decimal-places-for-everyone assumption (noted above) is flagged as a limitation to confirm rather than silently mishandled for currencies that violate it.

3. **Race conditions / duplicate or repeated decisions on the same expense** — e.g. two concurrent `approve` calls, `approve` after it's already `rejected`, or `approve` called twice on the same expense. Handled by making the state transition a single conditional `UPDATE expenses SET status=?, decided_at=? WHERE id=? AND status='pending'` inside one transaction, rather than read-then-write. If the update affects zero rows, return `409 Conflict` with the current status in the body, instead of silently overwriting, double-processing, or no-oping a decision — this covers both "conflicting" and "repeated" re-decisions identically.

## Verification (once implemented)
- `python -m pytest -q` — unit tests per endpoint: submit (INR passthrough + non-INR conversion), approve/reject happy path, approve/reject on an already-decided expense (expect 409), approve/reject on unknown id (expect 404), FX call failure (mock `httpx` to raise/timeout, expect 502/503).
- `python -m uvicorn app.main:app --reload` then exercise the five endpoints manually (e.g. via `curl` or the FastAPI `/docs` Swagger UI) to confirm the full submit → approve/reject journey end-to-end.
