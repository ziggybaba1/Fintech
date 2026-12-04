# AI-Assisted Engineering Log

> **No AI decides a payment.** The risk engine is deterministic and fully
> tested. AI appears in two places: as the engineering pair described below,
> and as an optional explanation layer that only phrases a decision the rules
> already made. Every AI-assisted change passed the same gates as a human
> change.

This document is the evidence trail for how AI was used on Sentinel: where it
helped, what it got wrong, how each defect was caught, and what the human
remained accountable for.

---

## TL;DR

| Signal | Result |
| --- | --- |
| Automated tests protecting the repo | **122** (89 API + 33 web) |
| Coverage gates enforced in CI | **85%** API / **75%** web (actual: ~96% / ~88%) |
| Defects found and fixed, each with a regression test | **12** |
| Runtime AI dependencies | **1 optional adapter; 0 required** |
| Human verification | Full suite + lint + build + live end-to-end smoke test |

AI was used as a **pair engineer**, not an autopilot: it audited the codebase,
proposed the architecture, wrote implementation and tests, traced failures, and
performed adversarial reviews. The engineer chose the scope, reviewed every
change, and owns the result.

---

## Where AI contributed

| Phase | Contribution | Evidence in the repo |
| --- | --- | --- |
| **Codebase audit** | Found a half-migrated Django Ninja/DRF stack, broken relative imports, empty test files, and missing URL wiring. | Dead Ninja layer removed; one DRF + spectacular pipeline. |
| **Architecture** | Proposed controller → serializer → service → ORM layers, a `RiskPolicy` port, deterministic wallet lock ordering, and idempotent transfers. | `apps/api/transactions/services/`, `fraud_detection/policy.py`, README SOLID table. |
| **Implementation** | Built the versioned API and the typed Next.js dashboard. | `apps/api/`, `apps/web/`. |
| **Test design** | Converted requirements into unit, contract, and component tests before declaring work done. | `apps/api/*/tests/`, `apps/web/src/**/*.test.tsx`. |
| **Debugging** | Read tracebacks, reproduced failures with a test, fixed the cause, kept the test. | 12-row debugging log in the [README](../README.md#debugging-log). |
| **Adversarial review** | Attacked the money flow: cross-user idempotency replay, user enumeration, rollback safety, reversal direction. | `test_idempotency_key_is_scoped_to_the_sender`, `EmailBackend`, reversal tests. |
| **Tooling** | Set up Ruff, pytest + coverage, ESLint flat config, Vitest threshold coverage, Docker, CI/CD. | `.github/workflows/`, `Dockerfile`s, `Makefile`. |
| **Documentation** | Wrote the README, this log, and `AGENTS.md` conventions for future AI changes. | `README.md`, `AGENTS.md`. |
| **AI feature** | Designed the optional risk-explanation layer: a provider port, OpenAI-compatible adapter, deterministic fallback, and mocked tests. | `apps/api/fraud_detection/explanation.py`, `fraud_detection/tests/`. |

---

## Case studies

### 1. The user manager that could never create a user

**Signal.** Registration tests failed with a `TypeError`: `create_user() got
multiple values for argument 'username'`.

**What AI did.** Instead of patching the test, it inspected Django's actual
`UserManager.create_user` signature in the installed version and confirmed the
mismatch: the model removes `username`, but the inherited manager still requires
it positionally. It added a failing test for the contract, implemented
`CustomUserManager` (`create_user`, `create_superuser`, email validation), and
re-ran the suite.

**Why it matters.** Every registration path was broken. The fix is covered by
`apps/api/users/tests/test_models.py`.

### 2. A guessed idempotency key could read someone else's transfer

**Signal.** A manual security review of the replay path — not a failing test.

**What AI did.** Traced the lookup: it matched `reference`, amount, and
recipient, but never the sender. An authenticated attacker who guessed a
predictable key (e.g. `payroll-42`) could receive another user's transfer
payload. It added the regression test first
(`test_idempotency_key_is_scoped_to_the_sender`), then added the sender check so
cross-user reuse returns `409` instead of data.

**Why it matters.** This is the class of bug tests usually miss because the
happy path works. AI was useful as an adversarial reviewer, not just a code
generator.

### 3. ESLint as a correctness teacher

**Signal.** `yarn lint` failed with `react-hooks/set-state-in-effect` in
`AppShell.tsx`.

**What AI did.** Rather than suppressing the rule, it restructured session
restore and dashboard loading into promise callbacks with an `active` cleanup
guard, eliminating synchronous cascading renders. It then re-ran the component
integration tests that cover session restore, login, sign-out, and top-up.

**Why it matters.** The change improved behaviour (no state updates after
unmount), not just the lint score.

### 4. Verifying the wired system, not just the test client

**Signal.** Unit tests can pass while settings, URLs, migrations, or auth
backends are misconfigured.

**What AI did.** Started a real Django server against a throwaway SQLite file and
ran the full journey with `curl`: register two accounts → top up → transfer
(`201`) → replay the same `Idempotency-Key` (`200` + `X-Idempotent-Replay:
true`) → assert both balances and the two ledger rows. The server was then
stopped and the database deleted.

**Why it matters.** This caught environment-level wiring that unit tests cannot.

---

## Prompt patterns that worked

These are the instruction styles that produced reviewable output. Short,
constraint-heavy prompts beat "build me an app".

**Architecture first**
> Read the repository and identify the smallest coherent domain to finish.
> Do not add features. Propose layers (controller, validation, service, data),
> transaction boundaries, and the exact tests you will write before coding.

**Test-first bug fix**
> Here is the traceback. Identify the root cause, not the symptom. Write a
> failing regression test first, then fix the implementation. Do not weaken or
> skip existing tests.

**Adversarial review**
> Act as a security reviewer for this transfer and idempotency flow. List
> concrete abuse cases with file/line references, rank by impact, and add a
> regression test for each real issue you fix.

**CI as a contract**
> Add CI that fails on lint, type errors, model/migration drift, coverage below
> the threshold, and a broken production build. Keep the jobs independent and
> cache dependencies.

**Definition of done**
> Change is not done until the failing test exists, `make test` and `make lint`
> pass, migrations are clean, and the README reflects any API change.

---

## Guardrails that make AI output safe to accept

1. **Executable specs.** Business rules live in tests; prose is secondary.
2. **Coverage and lint gates.** Ruff, ESLint, strict TypeScript, migration drift,
   and coverage thresholds run on every push and pull request.
3. **Small, layered changes.** Thin views and isolated services make AI diffs
   easy to review and roll back.
4. **Secrets discipline.** No `.env` file, token, or credential is ever pasted
   into a prompt or committed; configuration is environment-driven.
5. **Repository conventions.** [`AGENTS.md`](../AGENTS.md) defines the
   architecture rules and the definition of done for future AI-assisted work.
6. **Human accountability.** The engineer reviews the diff, challenges the
   design, runs the live smoke test, and owns the merge.

### Pull request checklist

Every change — human or AI — uses the same template:

- [ ] Behaviour is covered by a test that fails without the change.
- [ ] `make test` and `make lint` pass.
- [ ] No migrations are missing; `makemigrations --check` is clean.
- [ ] Money invariants still hold (atomicity, no negative balance, idempotency).
- [ ] No secrets, tokens, or sensitive request bodies are logged.
- [ ] API changes are reflected in `/api/docs/` and the README.

---

## The AI feature in the product

`POST /api/v1/risk/explain/` previews a hypothetical transfer and returns:

```json
{
  "allowed": false,
  "score": 90,
  "reason": "Amount exceeds the single-transfer limit of 10000.00.",
  "factors": ["single_transfer_limit"],
  "explanation": "This $10,000.00 transfer is blocked because it is at or above the $10,000.00 single-transfer limit. No funds were moved.",
  "source": "deterministic"
}
```

**The decision boundary is explicit.** `RuleBasedRiskPolicy` computes
`allowed`, `score`, `reason`, and `factors`. Only then does
`RiskExplanationService` ask an `ExplanationProvider` for prose. The LLM cannot
flip the decision, and it is never asked to.

**Ports and adapters**

| Piece | Responsibility |
| --- | --- |
| `RiskPolicy` | Deterministic authorization (block-list, cap, 24h velocity). |
| `ExplanationProvider` | Protocol for turning a decision + facts into text. |
| `DeterministicExplainer` | Always-available template; no network, no key. |
| `LLMExplainer` | OpenAI-compatible adapter (Z.ai, OpenAI, Groq, local, …) with a timeout and response validation. |
| `RiskExplanationService` | Orchestrates policy → provider → fallback. |

**Fallback triggers** — disabled feature, incomplete env config, timeout, HTTP
error, non-JSON body, unexpected response shape, or empty text. In every case
the response is still useful and `source` is `"deterministic"`.

**Privacy** — the prompt contains amounts, limits, the decision, and stable rule
factors. It contains no emails, names, tokens, or account identifiers.

**Tests** — the adapter is exercised with an injected HTTP callable; the service
with fake providers that succeed, raise, or return empty text; the endpoint with
mocked providers at the HTTP boundary. No test can reach the network. The
`settings_test.py` default keeps AI off unless a test explicitly enables it.

**Configuration** — `AI_EXPLANATIONS_ENABLED`, `LLM_BASE_URL`, `LLM_API_KEY`,
`LLM_MODEL`, `LLM_TIMEOUT_SECONDS`. The project runs fully without any of them.

---

## What AI did **not** do

Honesty is part of the showcase:

- It did not decide the product scope, domain, or trade-offs; those were chosen
  deliberately (single currency, sandbox funding, JWT in localStorage as a demo).
- It did not replace code review or verification. Several AI-generated changes
  were revised after lint, tests, or manual inspection.
- It did not run browser-based visual review; the UI is typechecked, unit and
  integration tested, and built, but not screenshot-reviewed end to end.
- It did not build the Docker images locally (no Docker daemon in the
  environment); the Compose file was validated and CI/CD builds them.

## Production hardening if this AI feature grows

The current layer is deliberately small. Before using it at scale:

- Build an evaluation set (factual accuracy, tone, refusal to suggest bypasses)
  and gate changes on it, not on vibes.
- Add response caching keyed by decision + factors to control cost and latency.
- Rate-limit per user and cap spend; log token usage without logging prompts.
- Version prompts and models, and record the version with each explanation.
- Expand PII redaction and define a retention policy with the provider.
- Keep the rule engine authoritative; add human-in-the-loop review for any
  action that actually moves money.

The existing safeguards — deterministic fallback, no decision authority, no PII
in prompts, timeout, mocked tests, and the feature being off by default — are the
minimum bar, not the finish line.
