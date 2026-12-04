import { formatDate, formatMoney } from "@/lib/money";
import type { LedgerEntry } from "@/lib/types";

type TransactionListProps = {
  entries: LedgerEntry[];
};

const STATUS_STYLES: Record<string, string> = {
  success: "bg-emerald-400/10 text-emerald-300",
  pending: "bg-amber-400/10 text-amber-300",
  processing: "bg-sky-400/10 text-sky-300",
  failed: "bg-rose-400/10 text-rose-300",
  reversed: "bg-slate-400/10 text-slate-300",
};

export function TransactionList({ entries }: TransactionListProps) {
  return (
    <section className="card">
      <div className="flex items-baseline justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-white">Ledger</h2>
          <p className="mt-1 text-sm text-slate-400">
            Every balance change, newest first.
          </p>
        </div>
        <span className="rounded-full border border-white/10 px-3 py-1 text-xs text-slate-400">
          {entries.length} {entries.length === 1 ? "entry" : "entries"}
        </span>
      </div>

      {entries.length === 0 ? (
        <p className="mt-6 rounded-xl border border-dashed border-white/10 px-4 py-8 text-center text-sm text-slate-500">
          No transactions yet. Add sandbox funds or send a transfer to get started.
        </p>
      ) : (
        <ul className="mt-4 divide-y divide-white/5">
          {entries.map((entry) => {
            const delta = Number(entry.balance_after) - Number(entry.balance_before);
            const isCredit = delta >= 0;
            const statusClass =
              STATUS_STYLES[entry.status] ?? "bg-slate-400/10 text-slate-300";
            return (
              <li key={entry.id} className="flex items-center gap-4 py-3.5">
                <span
                  aria-hidden="true"
                  className={`grid h-9 w-9 shrink-0 place-items-center rounded-full text-sm font-semibold ${
                    isCredit
                      ? "bg-emerald-400/10 text-emerald-300"
                      : "bg-rose-400/10 text-rose-300"
                  }`}
                >
                  {isCredit ? "↓" : "↑"}
                </span>

                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-medium text-slate-100">
                    {entry.description || entry.direction}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500">
                    {formatDate(entry.created_at)} · {entry.reference}
                  </p>
                </div>

                <div className="text-right">
                  <p
                    className={`text-sm font-semibold tabular-nums ${
                      isCredit ? "text-emerald-300" : "text-slate-200"
                    }`}
                  >
                    {isCredit ? "+" : "−"}
                    {formatMoney(entry.amount, entry.currency)}
                  </p>
                  <span
                    className={`mt-1 inline-block rounded-full px-2 py-0.5 text-[10px] font-semibold tracking-wide uppercase ${statusClass}`}
                  >
                    {entry.status}
                  </span>
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
