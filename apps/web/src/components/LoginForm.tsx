"use client";

import { useState, type FormEvent } from "react";

export type Credentials =
  | { mode: "login"; email: string; password: string }
  | {
      mode: "register";
      email: string;
      password: string;
      confirmPassword: string;
      firstName: string;
      lastName: string;
      acceptTerms: boolean;
    };

type LoginFormProps = {
  onSubmit: (credentials: Credentials) => Promise<void>;
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function LoginForm({ onSubmit }: LoginFormProps) {
  const [mode, setMode] = useState<"login" | "register">("login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [firstName, setFirstName] = useState("");
  const [lastName, setLastName] = useState("");
  const [acceptTerms, setAcceptTerms] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  function switchMode(next: "login" | "register") {
    setMode(next);
    setError(null);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);

    if (!EMAIL_PATTERN.test(email)) {
      setError("Enter a valid email address.");
      return;
    }
    if (password.length < 8) {
      setError("Password must be at least 8 characters.");
      return;
    }
    if (mode === "register" && password !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }
    if (mode === "register" && !acceptTerms) {
      setError("You must accept the terms of service.");
      return;
    }

    setPending(true);
    try {
      await onSubmit(
        mode === "login"
          ? { mode, email, password }
          : {
              mode,
              email,
              password,
              confirmPassword,
              firstName,
              lastName,
              acceptTerms,
            },
      );
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "Something went wrong. Please try again.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <div className="card w-full max-w-md">
      <div className="mb-6 flex items-center gap-3">
        <span className="grid h-10 w-10 place-items-center rounded-xl bg-emerald-400 text-lg font-black text-slate-950">
          S
        </span>
        <div>
          <h1 className="text-lg font-semibold text-white">Sentinel</h1>
          <p className="text-xs text-slate-400">Payments console</p>
        </div>
      </div>

      <h2 className="text-xl font-semibold text-white">
        {mode === "login" ? "Welcome back" : "Create your account"}
      </h2>
      <p className="mt-1 text-sm text-slate-400">
        {mode === "login"
          ? "Sign in to move money and inspect your ledger."
          : "A wallet is provisioned automatically."}
      </p>

      <form className="mt-6 space-y-4" onSubmit={handleSubmit} noValidate>
        {mode === "register" && (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label" htmlFor="first-name">
                First name
              </label>
              <input
                id="first-name"
                className="field"
                value={firstName}
                onChange={(event) => setFirstName(event.target.value)}
                autoComplete="given-name"
              />
            </div>
            <div>
              <label className="label" htmlFor="last-name">
                Last name
              </label>
              <input
                id="last-name"
                className="field"
                value={lastName}
                onChange={(event) => setLastName(event.target.value)}
                autoComplete="family-name"
              />
            </div>
          </div>
        )}

        <div>
          <label className="label" htmlFor="email">
            Email
          </label>
          <input
            id="email"
            type="email"
            className="field"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            autoComplete="email"
            placeholder="you@example.com"
          />
        </div>

        <div>
          <label className="label" htmlFor="password">
            Password
          </label>
          <input
            id="password"
            type="password"
            className="field"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            placeholder="At least 8 characters"
          />
        </div>

        {mode === "register" && (
          <>
            <div>
              <label className="label" htmlFor="confirm-password">
                Confirm password
              </label>
              <input
                id="confirm-password"
                type="password"
                className="field"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                autoComplete="new-password"
              />
            </div>
            <label className="flex items-start gap-2 text-sm text-slate-300">
              <input
                type="checkbox"
                className="mt-0.5 h-4 w-4 accent-emerald-400"
                checked={acceptTerms}
                onChange={(event) => setAcceptTerms(event.target.checked)}
              />
              I accept the terms of service.
            </label>
          </>
        )}

        {error && (
          <p role="alert" className="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
            {error}
          </p>
        )}

        <button type="submit" className="btn-primary" disabled={pending}>
          {pending
            ? mode === "login"
              ? "Signing in…"
              : "Creating account…"
            : mode === "login"
              ? "Sign in"
              : "Create account"}
        </button>
      </form>

      <p className="mt-5 text-center text-sm text-slate-400">
        {mode === "login" ? "Need an account?" : "Already registered?"}{" "}
        <button
          type="button"
          className="font-semibold text-emerald-300 hover:text-emerald-200"
          onClick={() => switchMode(mode === "login" ? "register" : "login")}
        >
          {mode === "login" ? "Create one" : "Sign in"}
        </button>
      </p>
    </div>
  );
}
