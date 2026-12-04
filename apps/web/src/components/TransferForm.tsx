"use client";

import { useState, type FormEvent } from "react";

import { formatMoney } from "@/lib/money";

export type TransferDraft = {
  recipient_email: string;
  amount: string;
  description: string;
};

type TransferFormProps = {
  onSubmit: (draft: TransferDraft) => Promise<void>;
  balance?: string;
  currency?: string;
};

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const AMOUNT_PATTERN = /^\d+(\.\d{1,2})?$/;

export function TransferForm({
  onSubmit,
  balance,
  currency = "USD",
}: TransferFormProps) {
  const [recipient, setRecipient] = useState("");
  const [amount, setAmount] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [success, setSuccess] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    setSuccess(null);

    if (!EMAIL_PATTERN.test(recipient)) {
      setError("Enter a valid recipient email.");
      return;
    }
    if (!AMOUNT_PATTERN.test(amount) || Number(amount) <= 0) {
      setError("Enter an amount greater than zero with at most 2 decimals.");
      return;
    }
    if (balance !== undefined && Number(amount) > Number(balance)) {
      setError("Amount exceeds your available balance.");
      return;
    }

    setPending(true);
    try {
      await onSubmit({
        recipient_email: recipient,
        amount,
        description: description.trim(),
      });
      setSuccess(`Sent ${formatMoney(amount, currency)} to ${recipient}.`);
      setRecipient("");
      setAmount("");
      setDescription("");
    } catch (submitError) {
      setError(
        submitError instanceof Error ? submitError.message : "Transfer failed.",
      );
    } finally {
      setPending(false);
    }
  }

  return (
    <section className="card">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-white">Send money</h2>
          <p className="mt-1 text-sm text-slate-400">
            Transfers are atomic and recorded in both ledgers.
          </p>
        </div>
        {balance !== undefined && (
          <span className="rounded-full border border-white/10 px-3 py-1 text-xs text-slate-400">
            {formatMoney(balance, currency)} available
          </span>
        )}
      </div>

      <form className="mt-5 space-y-4" onSubmit={handleSubmit} noValidate>
        <div>
          <label className="label" htmlFor="recipient">
            Recipient email
          </label>
          <input
            id="recipient"
            className="field"
            value={recipient}
            onChange={(event) => setRecipient(event.target.value)}
            placeholder="grace@example.com"
            autoComplete="email"
          />
        </div>

        <div className="grid grid-cols-1 gap-4 sm:grid-cols-[1fr_1.4fr]">
          <div>
            <label className="label" htmlFor="amount">
              Amount ({currency})
            </label>
            <input
              id="amount"
              className="field"
              inputMode="decimal"
              value={amount}
              onChange={(event) => setAmount(event.target.value)}
              placeholder="0.00"
            />
          </div>
          <div>
            <label className="label" htmlFor="description">
              Note (optional)
            </label>
            <input
              id="description"
              className="field"
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              placeholder="Rent split"
              maxLength={255}
            />
          </div>
        </div>

        {error && (
          <p role="alert" className="rounded-lg bg-rose-500/10 px-3 py-2 text-sm text-rose-300">
            {error}
          </p>
        )}
        {success && (
          <p role="status" className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm text-emerald-300">
            {success}
          </p>
        )}

        <button type="submit" className="btn-primary" disabled={pending}>
          {pending ? "Sending…" : "Send transfer"}
        </button>
      </form>
    </section>
  );
}
