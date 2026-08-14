# ExpenseFlow — Handoff Notes

## What it does

ExpenseFlow is a small web service for submitting and approving expenses.
It covers one flow: someone submits an expense (what it was for, how much,
and in what currency), the system records it as "pending," and an approver
later approves or rejects it. Every amount is also converted into a single
base currency (INR) so that pending and decided expenses can be compared
on equal footing. There's also a small extra feature that asks an AI
service to write a short plain-English summary of spending patterns across
all recorded expenses.

This is a proof of concept, built to prove out the idea and the data model.
It is not hardened for production use yet (see below).

## How to run it

```bash
python -m venv .venv
source .venv/bin/activate
pip install fastapi uvicorn sqlalchemy httpx "pydantic>=2" pytest python-dotenv anthropic
python -m uvicorn app.main:app --reload
```

The database file (`expenseflow.db`) and its one table are created
automatically the first time the app starts. Once it's running, open
`http://127.0.0.1:8000/docs` in a browser — that page lets you try every
endpoint by hand without writing any code. The AI summary feature needs an
`ANTHROPIC_API_KEY` environment variable set; without it, that one endpoint
will fail but everything else still works.

## Inputs and outputs

You submit an expense with three fields: a description, an amount (in
whole cents/paise — e.g. `2500` means 25.00, never a decimal like `25.00`
itself, to avoid rounding bugs), and a 3-letter currency code like `USD` or
`INR`. The system hands back the same expense with an id, its status
(`pending`), and the converted base-currency amount.

From there you can list all expenses (optionally filtered to just pending,
approved, or rejected ones), look up one expense by id, list the most
recently submitted ones, or approve/reject a pending one by id. Approving
or rejecting something twice, or approving something already rejected, is
rejected with a clear error rather than silently allowed. The AI summary
endpoint takes no input and returns a short written overview of all stored
expenses.

## Known limitations

- **Currency conversion is fake.** Every submitted amount is copied
  straight into the base-currency field unchanged, regardless of which
  currency was submitted. The real conversion (calling an external rate
  service) was never wired in — it's a placeholder today.
- **Nothing checks who is making a request.** Anyone who can reach the
  service can submit, approve, or reject any expense. There is no login,
  no user accounts, and no record of who approved what.
- **There are no automated tests yet**, even though the project is set up
  to run them (`pytest`). Changes are currently only checked by hand.
- The AI summary feature depends on an external service being available
  and configured; if that service is slow or down, that one feature fails
  gracefully but the rest of the app is unaffected.

## Top 3 things to fix before production

1. **Wire in real currency conversion.** Right now every expense silently
   reports the wrong converted amount unless it happens to already be in
   the base currency. This is the single most misleading gap — the data
   looks correct but usually isn't.
2. **Add authentication and authorization.** Before real money or real
   people's expense claims go through this, there needs to be a way to
   know who is submitting and who is approving, and to stop anyone else
   from doing either.
3. **Write automated tests covering the core flow** (submit, list,
   approve, reject, and the error cases like double-approval or a
   missing expense id), so future changes can be verified quickly and
   safely instead of only by manual testing.
