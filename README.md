# Sentinel — Payments & Ledger Console

A small, production-shaped payments platform built as a **monorepo**: a
versioned Django REST API with an immutable double-entry ledger, plus a
modern Next.js dashboard that consumes it.

The goal is not to model every corner of a bank. It is to demonstrate the
engineering habits behind reliable money movement: clear boundaries,
transactional integrity, idempotency, risk checks, contract tests, a real CI/CD
pipeline, and documentation that explains the *why*.

> **AI-assisted, verifiably.** AI was used as a pair engineer — audit,
> architecture, implementation, debugging, and adversarial review — with tests
> and CI as the contract. See [docs/AI_ENGINEERING.md](docs/AI_ENGINEERING.md)
> for case studies, prompts, and guardrails. AI also powers an optional
> risk-explanation layer that never makes the decision.

```
┌────────────────────┐        JWT / JSON         ┌──────────────────────────┐
│  Next.js 16        │ ────────────────────────▶ │  Django 5.2 + DRF 3.18   │
│  React 19          │ ◀──────────────────────── │  /api/v1/...             │
│  Tailwind 4        │                           │                          │
└────────────────────┘                           │  views → serializers     │
                                                 │        → services        │
                                                 │        → ORM / ledger    │
                                                 └────────────┬─────────────┘
                                                              │
                                              ┌───────────────┴──────────────┐
                                              │ PostgreSQL (prod / compose)  │
                                              │ SQLite (tests / zero-config) │
                                              └──────────────────────────────┘
```

---

## Features

### Payments API (`apps/api`)

- **Email-first auth** with JWT access/refresh tokens and a custom
  authentication backend.
- **Automatic wallet provisioning** during registration, inside the same
  database transaction as the user insert.
- **Atomic transfers**: sender debit, recipient credit, and both ledger rows
  are written in one transaction. Any failure rolls everything back.
- **Row-level locking** (`SELECT … FOR UPDATE`) on both wallets in a
  deterministic order to prevent double-spends and deadlocks.
- **Idempotent retries** via the `Idempotency-Key` header. Replaying a request
  returns the original transfer (`200`) instead of moving money twice;
  reusing a key with a different payload returns `409`.
- **Rule-based risk engine**: recipient block-list, per-transfer cap, and a
  rolling 24-hour spending limit. The transfer service depends on a
  `RiskPolicy` **protocol**, so an ML scorer can be dropped in without touching
  the money-movement code.
- **AI risk explanations (optional)**: `POST /api/v1/risk/explain/` previews a
  transfer, returns the deterministic decision, and phrases it in plain
  English through any OpenAI-compatible model. The rule engine stays
  authoritative; a deterministic template always backs the LLM, so the endpoint
  works with no key, no model, and no network.
- **Immutable ledger**: every balance change appends a `Transaction` row with
  `balance_before`, `balance_after`, currency, timestamp, and reference.
- **Searchable history** with pagination, status filtering, and strict
  per-user scoping.
- **Operational surface**: `/api/health/`, OpenAPI schema, Swagger UI, ReDoc,
  and Django admin registrations.
- **Domain errors mapped once** at the HTTP boundary to consistent
  `{ detail, code }` responses (`422`, `403`, `404`, `409`).

### Dashboard (`apps/web`)

- Login and registration flows with client-side validation.
- Wallet balance, sandbox top-up, transfer form, and live ledger view.
- Typed API client with centralised error normalisation (`ApiError`).
- Session restore from `localStorage`, validated against `/profile/`,
  with automatic sign-out on `401`.
- Responsive Tailwind UI with accessible labels and roles.
- **33 component/unit/integration tests** with Vitest + Testing Library.

### Engineering

- **Monorepo** with independent, reproducible toolchains (Poetry, Yarn).
- **89 API tests** at ~96% coverage; **33 web tests** at ~88% coverage.
- GitHub Actions **CI** (lint, typecheck, migrations drift, tests, build) and
  **CD** (Docker images published to GHCR).
- Docker Compose stack (Postgres + API + web) for a one-command demo.
- Ruff + ESLint + strict TypeScript, all enforced in CI.
- Documented debugging log of real defects found and fixed (see below).
- **AI engineering log** with contribution map, case studies, prompts, and
  review guardrails ([docs/AI_ENGINEERING.md](docs/AI_ENGINEERING.md)).

---

## Repository layout

```
.
├── apps/
│   ├── api/                    # Django REST API
│   │   ├── common/             # domain errors, exception mapping, pagination
│   │   ├── config/             # settings, versioned URLs, test settings
│   │   ├── fraud_detection/    # risk policy, AI explanation, risk models
│   │   ├── transactions/       # wallets, transfers, ledger, services
│   │   ├── users/              # email auth, registration, profile
│   │   └── tests/              # pytest suites (per app + conftest)
│   └── web/                    # Next.js App Router client
│       ├── src/app/            # layout, page, global styles
│       ├── src/components/     # AppShell, LoginForm, TransferForm, ledger
│       ├── src/lib/            # typed API client, money helpers, session
│       └── vitest.setup.ts
├── docs/
│   └── AI_ENGINEERING.md       # AI usage evidence, case studies, guardrails
├── .github/
│   ├── workflows/              # ci.yml, cd.yml
│   └── pull_request_template.md
├── docker-compose.yml
├── Makefile
└── README.md
```

### API layering

```
HTTP request
   │
   ▼
View / controller        thin: auth, status codes, pagination
   │
   ▼
Serializer               input validation and output shaping
   │
   ▼
Application service      business rules, transaction boundary, locking
   │
   ├── RiskPolicy (port) ──▶ RuleBasedRiskPolicy (adapter)
   ├── ExplanationProvider ──▶ LLM adapter ──▶ deterministic fallback
   │
   ▼
Django ORM + ledger      Wallet, Transaction, Transfer
```

---

## SOLID in practice

| Principle | Where it shows up |
| --- | --- |
| **Single responsibility** | Serializers validate, views translate HTTP, services own business rules, `common/exceptions_handler.py` maps errors. |
| **Open/closed** | `TransferService` is closed for modification but open for extension through a new `RiskPolicy` implementation. |
| **Liskov substitution** | Any `RiskPolicy` can replace `RuleBasedRiskPolicy`; the test suite proves it with a `DenyAllPolicy` double. |
| **Interface segregation** | Small protocols and focused serializers/endpoints instead of a god-service. |
| **Dependency inversion** | The transfer path depends on `RiskPolicy` and the explanation path on `ExplanationProvider`, not their implementations; HTTP concerns stay at the boundary. |

---

## API reference

Base URL: `http://localhost:8000`

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| `POST` | `/api/v1/auth/register/` | – | Create user + wallet, return tokens |
| `POST` | `/api/v1/auth/login/` | – | Email/password login |
| `POST` | `/api/v1/auth/refresh/` | – | Exchange refresh token |
| `GET` | `/api/v1/profile/` | JWT | Current user |
| `PATCH` | `/api/v1/profile/` | JWT | Update name / phone |
| `GET` | `/api/v1/wallets/me/` | JWT | Balance and currency |
| `POST` | `/api/v1/wallets/me/top-up/` | JWT | Sandbox funding (env-gated) |
| `GET` | `/api/v1/transactions/` | JWT | Ledger history (`?status=`, `?page=`) |
| `GET` | `/api/v1/transfers/` | JWT | Transfers sent by the user |
| `POST` | `/api/v1/transfers/` | JWT | Create transfer |
| `POST` | `/api/v1/risk/explain/` | JWT | Preview and explain a risk decision (no money moves) |
| `GET` | `/api/health/` | – | Liveness + DB probe |
| `GET` | `/api/docs/` | – | Swagger UI |
| `GET` | `/api/schema/` | – | OpenAPI 3 schema |

### Example: register → top up → transfer

```bash
# 1. Register (a wallet is created automatically)
curl -s -X POST http://localhost:8000/api/v1/auth/register/ \
  -H 'Content-Type: application/json' \
  -d '{
    "email": "ada@example.com",
    "password": "S3curePass!23",
    "password_confirm": "S3curePass!23",
    "first_name": "Ada",
    "last_name": "Lovelace",
    "terms_accepted": true
  }'

# 2. Fund the demo wallet (sandbox only)
curl -s -X POST http://localhost:8000/api/v1/wallets/me/top-up/ \
  -H "Authorization: Bearer $ACCESS" \
  -H 'Content-Type: application/json' \
  -d '{"amount": "500.00"}'

# 3. Transfer money.
#    Retry this exact request safely with the same Idempotency-Key.
curl -s -X POST http://localhost:8000/api/v1/transfers/ \
  -H "Authorization: Bearer $ACCESS" \
  -H 'Idempotency-Key: payroll-september-ada-001' \
  -H 'Content-Type: application/json' \
  -d '{
    "recipient_email": "grace@example.com",
    "amount": "125.50",
    "description": "Rent split"
  }'

# 4. Preview the risk decision before sending (never moves money).
#    source is "ai" when an LLM is configured and healthy, otherwise
#    "deterministic" — the explanation is always present either way.
curl -s -X POST http://localhost:8000/api/v1/risk/explain/ \
  -H "Authorization: Bearer $ACCESS" \
  -H 'Content-Type: application/json' \
  -d '{"recipient_email": "grace@example.com", "amount": "10000.00"}'
```

Error shape is stable across the API:

```json
{ "detail": "Insufficient funds for this transfer.", "code": "insufficient_funds" }
```

---

## Money invariants

These are the rules the test suite protects:

1. **Every transfer creates exactly two ledger rows** — one debit, one credit —
   with matching amounts and references.
2. **Balances change only through the service layer**, inside a database
   transaction. The ledger is append-only.
3. **No negative balances.** Funds are checked after row locks are acquired.
4. **Retries are safe.** `Idempotency-Key` maps to a unique transfer reference;
   a replay returns the existing transfer and sets `X-Idempotent-Replay: true`.
5. **Risky transfers move no money.** Policy denial happens before any balance
   mutation; the rollback is covered by tests.
6. **Amounts are normalised to two decimal places** with `ROUND_HALF_UP`.

Assumption for this demo: all wallets are single-currency and `amount_in_usd`
uses a 1:1 rate. Multi-currency FX is listed under next steps.

---

## Testing

```bash
# API — pytest + pytest-django, in-memory SQLite, coverage gate at 85%
cd apps/api && poetry run pytest

# Web — Vitest + Testing Library + jsdom, coverage thresholds enforced
cd apps/web && yarn test:coverage
```

### What is covered

| Layer | Examples |
| --- | --- |
| Domain services | atomic transfer, insufficient funds rollback, currency mismatch, inactive wallets, risk denial, idempotent replay/conflict |
| Model regressions | ledger fields on credit/debit, reversal semantics, failure timestamps |
| Risk engine | block-list, per-transfer cap, 24h velocity cap |
| AI explanations | deterministic fallback, provider success/failure/empty, config gates, HTTP adapter request/response, no PII in prompts, endpoint wiring |
| HTTP contracts | auth, profile, wallet, top-up, transfers, ledger scoping, idempotency header, 401/403/422/409 mapping, schema availability |
| Web | form validation, API error display, signed amount rendering, session restore, sign-out, top-up refresh |
| Web transport | JSON bodies, bearer header, idempotency header, `ApiError` normalisation, network failure |

**Current results:** 89 API tests / ~96% coverage · 33 web tests / ~88% coverage.
CI fails if coverage drops below the configured gates.

### Why this combination

- Unit tests pin business rules without HTTP noise.
- API contract tests prove the versioned surface and error mapping.
- Component tests exercise user-visible behaviour, not implementation details.
- A deliberate gap: browser E2E and true concurrent Postgres tests are not
  included; see next steps.

---

## Debugging log

This project started from a scaffold whose tests were empty. These are real
defects found while making the suite pass — each has a regression test.

| Symptom | Root cause | Fix |
| --- | --- | --- |
| `ImportError: cannot import name 'UserRegistrationService'` | An old `users/services/` package shadowed the new `users/services.py` module. | Removed the stale package and consolidated the service. |
| `TypeError` on every `create_user(email=…)` | `CustomUser` inherited Django's `UserManager`, whose signature requires `username`, a field the model removes. | Added `CustomUserManager` and wired `objects = CustomUserManager()`. |
| `authenticate(email=…, password=…)` always returned `None` | Default `ModelBackend` only reads the `username` kwarg. | Added an `EmailBackend`, including a constant-time dummy hash for unknown emails. |
| `NameError: timezone` when marking transactions successful/failed | Missing `from django.utils import timezone`. | Imported it and covered the lifecycle in tests. |
| `IntegrityError` from `Wallet.credit()` / `.debit()` | Ledger rows were created without required `amount_in_usd`, `currency`, and `balance_before` fields. | Completed the ledger write and normalised amounts. |
| Reversal restored money in the wrong direction and rejected valid transactions | Inverted status guard and an unconditional credit. | Reversal now requires `SUCCESS`, derives debit/credit direction from the ledger, and marks the original `REVERSED`. |
| A guessed idempotency key could return another user's transfer | The replay lookup only compared amount and recipient, not the sender. | Replay is scoped to the authenticated sender; cross-user reuse returns `409`. |
| Top-up raised a `500` for users created outside registration | The service assumed the wallet already existed. | The wallet is provisioned inside the top-up transaction before locking. |
| CORS blocked the browser despite configuration | `corsheaders` was installed but `CorsMiddleware` was missing. | Registered the middleware at the top of the stack. |
| Fraud risk updates crashed on `.delay()` | The model imported a non-existent `tasks` module and assumed a Celery broker. | Replaced with structured logging; Celery is out of scope for this demo. |
| Mixed Django Ninja + DRF scaffolding with broken relative imports (`...models`, `...schemas`) | Two API stacks were built halfway. | Removed the Ninja layer and standardised on DRF + drf-spectacular. |
| ESLint failed the web build with `react-hooks/set-state-in-effect` | Session restore and dashboard fetch called `setState` synchronously inside an effect. | Moved state updates into promise callbacks with an `active` cleanup guard. |

The lesson repeated here: **write the failing test first, fix the cause, keep the
test**.

---

## CI/CD

### CI — `.github/workflows/ci.yml`

Runs on every push and pull request:

**API job**
1. Install Poetry and dependencies.
2. `ruff check .`
3. Django system check with test settings.
4. `makemigrations --check --dry-run` (fails on model/migration drift).
5. `pytest` with the coverage gate.

**Web job**
1. `yarn install --frozen-lockfile`.
2. `eslint .` and `tsc --noEmit`.
3. `vitest run --coverage`.
4. `next build` for a real production build.

### CD — `.github/workflows/cd.yml`

On pushes to `main` (or manual dispatch), builds both Docker images with
Buildx and publishes them to GitHub Container Registry:

```
ghcr.io/<owner>/<repo>/sentinel-api:latest
ghcr.io/<owner>/<repo>/sentinel-web:latest
```

Image tags also include the branch and commit SHA. `NEXT_PUBLIC_API_URL` comes
from the repository variable of the same name, so the same pipeline can target
staging or production without code changes.

---

## Getting started

### Option A — Docker (one command)

```bash
docker compose up --build
```

- Web: <http://localhost:3000>
- API docs: <http://localhost:8000/api/docs/>
- Health: <http://localhost:8000/api/health/>
- Postgres: `localhost:5432` (`sentinel` / `sentinel`)

Create an account in the UI, click **Add $500 sandbox funds**, then send a
transfer to a second account you register in an incognito window.

### Option B — local toolchains

Requirements: Python 3.11+, Poetry 2.x, Node 22+, Yarn 1.x.

```bash
make install

# Terminal 1 — API (SQLite fallback, no external services required)
make dev-api

# Terminal 2 — dashboard
make dev-web
```

No `.env` is required for local development: `SECRET_KEY`, `DEBUG`, hosts, and
SQLite fall back to safe development values. To use Postgres, copy an example
env file and set `DATABASE_URL`:

```bash
cp apps/api/.env.example apps/api/.env
make migrate
```

### Environment variables

| Variable | Default | Notes |
| --- | --- | --- |
| `SECRET_KEY` | dev-only value | **Required** in production |
| `DEBUG` | `True` | Set `False` in production |
| `DATABASE_URL` | SQLite | `postgresql://…` in production |
| `ALLOWED_HOSTS` | local hosts | Comma-separated |
| `CORS_ALLOWED_ORIGINS` | `http://localhost:3000` | Comma-separated |
| `SANDBOX_TOPUP_ENABLED` | `True` | **Disable** outside demos |
| `RISK_BLOCK_AMOUNT` | `10000` | Per-transfer cap |
| `RISK_DAILY_LIMIT` | `25000` | Rolling 24h cap |
| `AI_EXPLANATIONS_ENABLED` | `False` | Optional LLM phrasing; decision is still deterministic |
| `LLM_BASE_URL` | – | Any OpenAI-compatible endpoint (e.g. Z.ai, OpenAI, Groq) |
| `LLM_API_KEY` | – | Server-side only; never commit |
| `LLM_MODEL` | – | Provider model id |
| `LLM_TIMEOUT_SECONDS` | `5` | On timeout/error the deterministic text is used |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | Baked into the web build |

Other commands:

```bash
make test        # both suites
make lint        # ruff + eslint + tsc
make migrate
make down        # stop compose and remove volumes
```

---

## AI-assisted engineering

AI was used as a **pair engineer with a review trail**, not as unverified
autocomplete. The full log — contribution map, prompt patterns, case studies,
and limitations — lives in **[docs/AI_ENGINEERING.md](docs/AI_ENGINEERING.md)**.

**How it was used**

1. **Codebase audit.** The AI mapped the scaffold, found the half-migrated
   Ninja/DRF stack, broken relative imports, empty tests, and unwired URLs.
2. **Architecture-first design.** It proposed the layered flow (controller →
   serializer → service → ORM), a `RiskPolicy` port, deterministic lock order,
   and idempotent transfers before writing endpoint code.
3. **Test-first debugging.** Each failure was reproduced with a failing test,
   diagnosed from the traceback, fixed at the root, and kept as a regression
   guard. Twelve defects are documented in the debugging log above.
4. **Adversarial review.** It attacked the money flow and found a real issue:
   an idempotency key was not scoped to the sender, so a guessed key could
   return another user's transfer. A failing test was added before the fix.
5. **Live verification.** A real server was exercised with `curl` through
   register → top-up → transfer → replay, asserting balances and ledger rows —
   not just the test client.

**What kept it honest**

| Guardrail | Implementation |
| --- | --- |
| Executable specs | 122 unit, contract, and component tests |
| Static gates | Ruff, ESLint, strict TypeScript, migration drift |
| Coverage gates | 85% API / 75% web, enforced in CI |
| Build gate | Production `next build` on every push |
| Conventions | [`AGENTS.md`](AGENTS.md) for future AI-assisted changes |
| Review trail | [PR template](.github/pull_request_template.md) with AI disclosure |

**AI in the product.** The optional risk-explanation layer follows the same
rule: `RuleBasedRiskPolicy` decides, then `ExplanationProvider` may phrase the
result. The adapter speaks the OpenAI-compatible chat-completions protocol, so
Z.ai, OpenAI, Groq, or a local model can be swapped via environment variables.
It gets no emails or account identifiers, only amounts and rule factors; on a
missing key, timeout, HTTP error, bad payload, or empty output it falls back to
`DeterministicExplainer`. Tests inject fake providers and an injected HTTP
callable, so the suite never touches the network.

**Honest limits:** the UI was not screenshot-reviewed and Docker images were not
built locally (no daemon); CI/CD builds them. The AI layer improves wording, not
policy — an LLM should never be the final authorization decision for money
movement.

The point is not that AI wrote code. It is that the *process* — executable
specs, narrow layers, and CI — makes AI-generated changes safe to accept.

---

## Design decisions and trade-offs

- **DRF over Django Ninja.** The scaffold mixed both. One framework, one schema
  pipeline (drf-spectacular), less cognitive load.
- **Services over fat models/serializers.** Money movement needs a transaction
  boundary and locks; that belongs in an application service, not a serializer.
- **JWT in `localStorage`.** Simple for a demo, but exposed to XSS. Production
  should use short-lived access tokens in memory plus refresh tokens in
  `httpOnly`, `Secure`, `SameSite=Strict` cookies with CSRF protection.
- **SQLite in tests.** Fast and hermetic. Real row-lock behaviour is a
  Postgres concern and should be tested against Postgres in a nightly job.
- **Sandbox top-ups.** Deliberately gated by an env flag so the demo is
  runnable without a payment processor, and impossible to enable by accident in
  production.
- **Single-currency transfers.** FX is modelled in the schema (`exchange_rate`,
  `amount_in_usd`) but not quoted; a real implementation needs a rate provider
  and a treasury policy.

### Next steps

- Playwright E2E for the login → top-up → transfer journey.
- Postgres-backed concurrency tests for double-spend attempts.
- Refresh-token rotation and httpOnly cookie storage.
- Domain events/outbox for notifications and analytics.
- OpenTelemetry traces and structured request IDs.
- Rate limiting per user/IP on auth and transfer endpoints.

---

## License

No license file is included. Add one before distributing the code.
