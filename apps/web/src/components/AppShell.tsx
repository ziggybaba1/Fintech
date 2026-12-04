"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, createApiClient, DEFAULT_API_URL } from "@/lib/api";
import { formatMoney } from "@/lib/money";
import { clearTokens, loadTokens, saveTokens } from "@/lib/session";
import type { AuthResponse, LedgerEntry, TokenPair, User, Wallet } from "@/lib/types";

import { LoginForm, type Credentials } from "./LoginForm";
import { TransactionList } from "./TransactionList";
import { TransferForm, type TransferDraft } from "./TransferForm";

type Session = { user: User; tokens: TokenPair };

function errorMessage(error: unknown): string {
  return error instanceof Error ? error.message : "Something went wrong.";
}

function BrandMark() {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-9 w-9 place-items-center rounded-xl bg-emerald-400 text-base font-black text-slate-950">
        S
      </span>
      <div className="leading-tight">
        <p className="text-sm font-semibold tracking-tight text-white">Sentinel</p>
        <p className="text-[11px] text-slate-400">Payments console</p>
      </div>
    </div>
  );
}

export function AppShell() {
  const [session, setSession] = useState<Session | null>(null);
  const [booting, setBooting] = useState(true);
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [entries, setEntries] = useState<LedgerEntry[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [toppingUp, setToppingUp] = useState(false);

  const signOut = useCallback(() => {
    clearTokens();
    setSession(null);
    setWallet(null);
    setEntries([]);
    setError(null);
  }, []);

  // Restore a stored session, validating it against the API. All state
  // updates happen in promise callbacks, never synchronously in the effect.
  useEffect(() => {
    const tokens = loadTokens();
    let active = true;

    const restore = tokens
      ? createApiClient(tokens.access)
          .me()
          .then((user) => {
            if (active) {
              setSession({ user, tokens });
            }
          })
          .catch(() => {
            clearTokens();
          })
      : Promise.resolve();

    restore.finally(() => {
      if (active) {
        setBooting(false);
      }
    });

    return () => {
      active = false;
    };
  }, []);

  const refresh = useCallback(async () => {
    if (!session) {
      return;
    }
    const client = createApiClient(session.tokens.access);
    const [walletData, ledger] = await Promise.all([
      client.wallet(),
      client.transactions(),
    ]);
    setWallet(walletData);
    setEntries(ledger.results);
    setError(null);
  }, [session]);

  useEffect(() => {
    if (!session) {
      return;
    }

    let active = true;
    const client = createApiClient(session.tokens.access);
    Promise.all([client.wallet(), client.transactions()])
      .then(([walletData, ledger]) => {
        if (!active) {
          return;
        }
        setWallet(walletData);
        setEntries(ledger.results);
        setError(null);
      })
      .catch((refreshError: unknown) => {
        if (!active) {
          return;
        }
        if (refreshError instanceof ApiError && refreshError.status === 401) {
          signOut();
        } else {
          setError(errorMessage(refreshError));
        }
      });

    return () => {
      active = false;
    };
  }, [session, signOut]);

  async function handleAuthenticate(credentials: Credentials) {
    const client = createApiClient();
    let auth: AuthResponse;
    if (credentials.mode === "login") {
      auth = await client.login(credentials.email, credentials.password);
    } else {
      auth = await client.register({
        email: credentials.email,
        password: credentials.password,
        password_confirm: credentials.confirmPassword,
        first_name: credentials.firstName,
        last_name: credentials.lastName,
        terms_accepted: credentials.acceptTerms,
      });
    }

    saveTokens(auth.tokens);
    setSession({ user: auth.user, tokens: auth.tokens });
    setBooting(false);
  }

  async function handleTransfer(draft: TransferDraft) {
    if (!session) {
      throw new Error("You are signed out.");
    }
    const idempotencyKey =
      globalThis.crypto?.randomUUID?.() ?? `web-${Date.now()}`;
    await createApiClient(session.tokens.access).transfer(draft, idempotencyKey);
    await refresh();
  }

  async function handleTopUp() {
    if (!session || toppingUp) {
      return;
    }
    setToppingUp(true);
    setError(null);
    try {
      await createApiClient(session.tokens.access).topUp("500.00");
      await refresh();
    } catch (topUpError) {
      setError(errorMessage(topUpError));
    } finally {
      setToppingUp(false);
    }
  }

  if (booting) {
    return (
      <div className="grid min-h-screen place-items-center">
        <p className="animate-pulse text-sm text-slate-400">Loading console…</p>
      </div>
    );
  }

  if (!session) {
    return (
      <main className="mx-auto grid min-h-screen max-w-6xl items-center gap-12 px-6 py-16 lg:grid-cols-2">
        <section className="hidden lg:block">
          <BrandMark />
          <h1 className="mt-10 text-4xl font-semibold tracking-tight text-white">
            Move money with a ledger you can trust.
          </h1>
          <p className="mt-4 max-w-md text-base leading-relaxed text-slate-400">
            A versioned Django API and a typed Next.js client. Atomic transfers,
            double-entry ledger, idempotent retries and a rule-based risk engine.
          </p>
          <ul className="mt-8 space-y-3 text-sm text-slate-300">
            {[
              "JWT auth with email-first accounts",
              "Row-locked, all-or-nothing transfers",
              "OpenAPI docs and integration tests",
            ].map((item) => (
              <li key={item} className="flex items-center gap-3">
                <span className="grid h-5 w-5 place-items-center rounded-full bg-emerald-400/15 text-xs text-emerald-300">
                  ✓
                </span>
                {item}
              </li>
            ))}
          </ul>
          <a
            className="btn-ghost mt-8 w-fit"
            href={`${DEFAULT_API_URL}/api/docs/`}
            target="_blank"
            rel="noreferrer"
          >
            Open API docs ↗
          </a>
        </section>

        <div className="flex justify-center lg:justify-end">
          <LoginForm onSubmit={handleAuthenticate} />
        </div>
      </main>
    );
  }

  const displayName = session.user.first_name || session.user.email;

  return (
    <div className="min-h-screen">
      <header className="border-b border-white/5">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-6 py-4">
          <BrandMark />
          <div className="flex items-center gap-4">
            <div className="hidden text-right sm:block">
              <p className="text-sm font-medium text-slate-200">{displayName}</p>
              <p className="text-xs text-slate-500">{session.user.email}</p>
            </div>
            <button type="button" className="btn-ghost" onClick={signOut}>
              Sign out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-6 py-10">
        {error && (
          <p role="alert" className="mb-6 rounded-xl bg-rose-500/10 px-4 py-3 text-sm text-rose-300">
            {error}
          </p>
        )}

        <div className="grid gap-6 lg:grid-cols-[1.05fr_1fr]">
          <div className="space-y-6">
            <section className="card relative overflow-hidden">
              <div className="pointer-events-none absolute -top-24 -right-16 h-56 w-56 rounded-full bg-emerald-400/10 blur-3xl" />
              <p className="text-xs font-medium tracking-wider text-slate-400 uppercase">
                Available balance
              </p>
              <p className="mt-3 text-4xl font-semibold tracking-tight text-white tabular-nums">
                {wallet ? formatMoney(wallet.balance, wallet.currency) : "—"}
              </p>
              <div className="mt-4 flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded-full bg-emerald-400/10 px-2.5 py-1 font-medium text-emerald-300">
                  {wallet?.currency ?? "USD"}
                </span>
                <span className="rounded-full bg-white/5 px-2.5 py-1 text-slate-400">
                  Risk {session.user.risk_level}
                </span>
                <span className="rounded-full bg-white/5 px-2.5 py-1 text-slate-400">
                  Sandbox
                </span>
              </div>
              <button
                type="button"
                className="btn-ghost mt-5"
                onClick={handleTopUp}
                disabled={toppingUp}
              >
                {toppingUp ? "Adding funds…" : "Add $500 sandbox funds"}
              </button>
            </section>

            <TransferForm
              onSubmit={handleTransfer}
              balance={wallet?.balance}
              currency={wallet?.currency}
            />
          </div>

          <TransactionList entries={entries} />
        </div>
      </main>
    </div>
  );
}
