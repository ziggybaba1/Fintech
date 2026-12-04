import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";

import { TransferForm } from "./TransferForm";

describe("TransferForm", () => {
  it("validates the recipient email", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<TransferForm onSubmit={onSubmit} balance="500.00" />);

    await user.type(screen.getByLabelText("Recipient email"), "not-an-email");
    await user.type(screen.getByLabelText("Amount (USD)"), "10.00");
    await user.click(screen.getByRole("button", { name: "Send transfer" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Enter a valid recipient email.",
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("rejects amounts above the available balance", async () => {
    const onSubmit = vi.fn();
    const user = userEvent.setup();
    render(<TransferForm onSubmit={onSubmit} balance="25.00" />);

    await user.type(screen.getByLabelText("Recipient email"), "grace@example.com");
    await user.type(screen.getByLabelText("Amount (USD)"), "30.00");
    await user.click(screen.getByRole("button", { name: "Send transfer" }));

    expect(screen.getByRole("alert")).toHaveTextContent(
      "Amount exceeds your available balance.",
    );
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it("submits a valid transfer and confirms it", async () => {
    const onSubmit = vi.fn().mockResolvedValue(undefined);
    const user = userEvent.setup();
    render(<TransferForm onSubmit={onSubmit} balance="500.00" />);

    await user.type(screen.getByLabelText("Recipient email"), "grace@example.com");
    await user.type(screen.getByLabelText("Amount (USD)"), "10.50");
    await user.type(screen.getByLabelText("Note (optional)"), "Coffee");
    await user.click(screen.getByRole("button", { name: "Send transfer" }));

    expect(onSubmit).toHaveBeenCalledWith({
      recipient_email: "grace@example.com",
      amount: "10.50",
      description: "Coffee",
    });
    expect(await screen.findByRole("status")).toHaveTextContent(
      "Sent $10.50 to grace@example.com.",
    );
    expect(screen.getByLabelText("Amount (USD)")).toHaveValue("");
  });

  it("shows domain errors returned by the API", async () => {
    const onSubmit = vi
      .fn()
      .mockRejectedValue(new Error("Insufficient funds for this transfer."));
    const user = userEvent.setup();
    render(<TransferForm onSubmit={onSubmit} />);

    await user.type(screen.getByLabelText("Recipient email"), "grace@example.com");
    await user.type(screen.getByLabelText("Amount (USD)"), "10.00");
    await user.click(screen.getByRole("button", { name: "Send transfer" }));

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Insufficient funds for this transfer.",
    );
  });
});
