import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import type { LedgerEntry } from "@/lib/types";

import { TransactionList } from "./TransactionList";

function entry(overrides: Partial<LedgerEntry> = {}): LedgerEntry {
  return {
    id: "tx-1",
    reference: "TRF-ABC-D",
    amount: "100.00",
    currency: "USD",
    transaction_type: "transfer",
    direction: "Transfer",
    status: "success",
    balance_before: "500.00",
    balance_after: "400.00",
    description: "Rent split",
    created_at: "2026-12-04T10:30:00Z",
    ...overrides,
  };
}

describe("TransactionList", () => {
  it("shows an empty state", () => {
    render(<TransactionList entries={[]} />);

    expect(
      screen.getByText(/No transactions yet/),
    ).toBeInTheDocument();
  });

  it("renders outgoing and incoming entries with signed amounts", () => {
    render(
      <TransactionList
        entries={[
          entry(),
          entry({
            id: "tx-2",
            reference: "TOPUP-ABC",
            amount: "25.50",
            transaction_type: "credit",
            direction: "Credit",
            balance_before: "0.00",
            balance_after: "25.50",
            description: "Sandbox top-up",
          }),
        ]}
      />,
    );

    expect(screen.getByText("Rent split")).toBeInTheDocument();
    expect(screen.getByText("−$100.00")).toBeInTheDocument();
    expect(screen.getByText("Sandbox top-up")).toBeInTheDocument();
    expect(screen.getByText("+$25.50")).toBeInTheDocument();
    expect(screen.getByText("2 entries")).toBeInTheDocument();
  });
});
