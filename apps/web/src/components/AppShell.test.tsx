import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  createApiClient: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, createApiClient: mocks.createApiClient };
});

import { saveTokens } from "@/lib/session";
import type { LedgerEntry, User, Wallet } from "@/lib/types";

import { AppShell } from "./AppShell";

const user: User = {
  id: 1,
  email: "ada@example.com",
  first_name: "Ada",
  last_name: "Lovelace",
  phone_number: null,
  risk_level: "LOW",
  is_verified: false,
  created_at: "2026-12-04T10:00:00Z",
};

const wallet: Wallet = {
  id: 1,
  balance: "500.00",
  currency: "USD",
  is_active: true,
  updated_at: "2026-12-04T10:00:00Z",
};

const entry: LedgerEntry = {
  id: "tx-1",
  reference: "TOPUP-1",
  amount: "500.00",
  currency: "USD",
  transaction_type: "credit",
  direction: "Credit",
  status: "success",
  balance_before: "0.00",
  balance_after: "500.00",
  description: "Sandbox top-up",
  created_at: "2026-12-04T10:00:00Z",
};

function makeClient() {
  return {
    me: vi.fn().mockResolvedValue(user),
    wallet: vi.fn().mockResolvedValue(wallet),
    transactions: vi.fn().mockResolvedValue({
      count: 1,
      next: null,
      previous: null,
      results: [entry],
    }),
    login: vi.fn().mockResolvedValue({ user, tokens: { access: "a", refresh: "r" } }),
    register: vi.fn(),
    transfer: vi.fn().mockResolvedValue({}),
    topUp: vi.fn().mockResolvedValue({ ...wallet, balance: "1000.00" }),
  };
}

beforeEach(() => {
  window.localStorage.clear();
  mocks.createApiClient.mockReset();
});

afterEach(() => {
  vi.clearAllMocks();
});

describe("AppShell", () => {
  it("shows the login form when no session is stored", async () => {
    mocks.createApiClient.mockReturnValue(makeClient());

    render(<AppShell />);

    expect(await screen.findByText("Welcome back")).toBeInTheDocument();
    expect(screen.queryByText("Available balance")).not.toBeInTheDocument();
  });

  it("restores a stored session and renders the dashboard", async () => {
    saveTokens({ access: "access", refresh: "refresh" });
    const client = makeClient();
    mocks.createApiClient.mockReturnValue(client);

    render(<AppShell />);

    expect(await screen.findByText("$500.00")).toBeInTheDocument();
    expect(screen.getByText("Sandbox top-up")).toBeInTheDocument();
    expect(client.me).toHaveBeenCalled();
  });

  it("logs in and renders the dashboard", async () => {
    const client = makeClient();
    mocks.createApiClient.mockReturnValue(client);
    const browserUser = userEvent.setup();

    render(<AppShell />);
    await screen.findByText("Welcome back");

    await browserUser.type(screen.getByLabelText("Email"), user.email);
    await browserUser.type(screen.getByLabelText("Password"), "S3curePass!23");
    await browserUser.click(screen.getByRole("button", { name: "Sign in" }));

    expect(await screen.findByText("$500.00")).toBeInTheDocument();
    expect(client.login).toHaveBeenCalledWith(user.email, "S3curePass!23");
  });

  it("adds sandbox funds and refreshes the dashboard", async () => {
    saveTokens({ access: "access", refresh: "refresh" });
    const client = makeClient();
    mocks.createApiClient.mockReturnValue(client);
    const browserUser = userEvent.setup();

    render(<AppShell />);
    await screen.findByText("$500.00");

    await browserUser.click(
      screen.getByRole("button", { name: "Add $500 sandbox funds" }),
    );

    expect(client.topUp).toHaveBeenCalledWith("500.00");
    expect(client.wallet.mock.calls.length).toBeGreaterThanOrEqual(2);
  });

  it("signs out and clears the stored session", async () => {
    saveTokens({ access: "access", refresh: "refresh" });
    mocks.createApiClient.mockReturnValue(makeClient());
    const browserUser = userEvent.setup();

    render(<AppShell />);
    await screen.findByText("$500.00");

    await browserUser.click(screen.getByRole("button", { name: "Sign out" }));

    expect(await screen.findByText("Welcome back")).toBeInTheDocument();
    expect(window.localStorage.getItem("sentinel.tokens")).toBeNull();
  });

  it("shows an API error when the dashboard cannot load", async () => {
    saveTokens({ access: "access", refresh: "refresh" });
    const client = makeClient();
    client.wallet.mockRejectedValue(new Error("Ledger unavailable."));
    mocks.createApiClient.mockReturnValue(client);

    render(<AppShell />);

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Ledger unavailable.",
    );
  });
});
