# AGENTS.md — working agreements

Guidance for humans and AI agents changing this repository.

## Project

Monorepo for a payments demo:

- `apps/api` — Django 5.2 + DRF, Python 3.11, Poetry. Wallets, transfers,
  double-entry ledger, risk policy.
- `apps/web` — Next.js 16 App Router, React 19, TypeScript, Tailwind 4, Yarn 1.
  Vitest + Testing Library.

Read the root [`README.md`](README.md) first; it explains the architecture and
the money invariants.

## Commands (run from the repo root)

```bash
make install       # poetry install + yarn install
make test          # both suites
make lint          # ruff + eslint + tsc --noEmit
make dev-api       # http://localhost:8000 (SQLite fallback)
make dev-web       # http://localhost:3000
make up            # Docker Compose: Postgres + API + web
```

Focused runs:

```bash
cd apps/api && poetry run pytest transactions/tests/test_transfers.py -q
cd apps/web && yarn test src/components/TransferForm.test.tsx
```

## Architecture rules

- **Views are thin.** Authentication, permission, status codes, and pagination
  only. No business rules in views.
- **Serializers validate and shape data.** They may call an application service
  to create an object, but must not own transaction boundaries.
- **Services own use cases.** Money movement lives in
  `transactions/services/transfers.py` and must stay `@transaction.atomic`.
- **Domain code must not import DRF.** Raise errors from
  `common/exceptions.py`; map them once in `common/exceptions_handler.py`.
- **Depend on ports, not implementations.** New risk logic implements the
  `RiskPolicy` protocol; do not add conditionals to `TransferService` for a new
  vendor.
- **AI explains, rules decide.** An LLM may only phrase a decision computed by
  `RuleBasedRiskPolicy`. Never let a provider set `allowed`, `score`, or whether
  money moves. Every AI path must fall back to `DeterministicExplainer` on
  missing config, timeout, HTTP error, or unusable output.
- **No PII in prompts.** Send amounts, limits, and rule factors — not emails,
  names, tokens, or account identifiers.
- **The ledger is append-only.** Never update or delete a `Transaction` row;
  write a reversal instead.
- **Version the API by URL.** Add new public endpoints under `/api/v1/`; a
  breaking change requires `/api/v2/`, never an in-place break.

## Money invariants (must stay true)

1. A transfer writes exactly two ledger rows and updates both wallets in one
   transaction.
2. Lock wallets in ascending user-id order before checking funds.
3. No negative balance may be persisted.
4. Retried requests with the same `Idempotency-Key` must not move money twice.
5. Amounts are quantized to cents with `ROUND_HALF_UP`.
6. A denied risk decision must leave balances untouched.

## Testing rules

- **Every bug fix starts with a failing regression test.** The test stays.
- New service behaviour needs a unit test; new endpoints need an API contract
  test; new interactive components need a behaviour test (roles/labels, not
  implementation details).
- Do not lower coverage thresholds (`85%` API, `75%` web) or skip tests to make
  CI pass. Fix the cause or explain the deliberate exception in the PR.
- Tests must be hermetic: SQLite in memory, no network calls, no real clock
  dependence beyond fixed ISO strings. Mock LLM providers and inject the HTTP
  callable; keep `AI_EXPLANATIONS_ENABLED = False` in test settings by default.

## Style

- Python: Ruff (line length 100, import sorting). `poetry run ruff check .`
- TypeScript: strict mode, ESLint (`next/core-web-vitals` + typescript).
- Prefer explicit types at API boundaries and small pure helpers in `src/lib`.
- No new runtime dependency without a clear reason and a note in the README.

## Security

- Never commit `.env` files or secrets.
- Sandbox top-up is for demos only; keep it behind `SANDBOX_TOPUP_ENABLED` and
  default it off in production.
- Auth errors must use generic messages to avoid user enumeration.
- Do not log tokens, passwords, or full request bodies.

## Definition of done

- [ ] Behaviour is covered by a test that fails without the change.
- [ ] `make test` and `make lint` pass.
- [ ] Migrations are included and `makemigrations --check` is clean.
- [ ] API changes are reflected in `/api/docs/` and the README table.
- [ ] Money invariants above still hold.
