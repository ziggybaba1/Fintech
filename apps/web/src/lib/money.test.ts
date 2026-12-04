import { describe, expect, it } from "vitest";

import { formatDate, formatMoney } from "./money";

describe("formatMoney", () => {
  it("formats API decimal strings", () => {
    expect(formatMoney("1234.5")).toBe("$1,234.50");
    expect(formatMoney("0")).toBe("$0.00");
  });

  it("formats numbers", () => {
    expect(formatMoney(42)).toBe("$42.00");
  });

  it("uses the requested currency", () => {
    expect(formatMoney("10.00", "EUR")).toBe("€10.00");
  });

  it("returns a dash for invalid values", () => {
    expect(formatMoney("not-a-number")).toBe("—");
  });

  it("falls back when the currency code is unknown", () => {
    expect(formatMoney("10.00", "BOGUS")).toBe("10.00 BOGUS");
  });
});

describe("formatDate", () => {
  it("formats a valid ISO timestamp in UTC", () => {
    const formatted = formatDate("2026-12-04T10:30:00Z");

    expect(formatted).toContain("Dec 4");
    expect(formatted).toContain("10:30");
  });

  it("returns a dash for invalid timestamps", () => {
    expect(formatDate("not-a-date")).toBe("—");
  });
});
