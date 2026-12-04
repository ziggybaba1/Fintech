import { beforeEach, describe, expect, it } from "vitest";

import { clearTokens, loadTokens, saveTokens } from "./session";

const tokens = { access: "access-token", refresh: "refresh-token" };

beforeEach(() => {
  window.localStorage.clear();
});

describe("token storage", () => {
  it("round-trips tokens", () => {
    saveTokens(tokens);

    expect(loadTokens()).toEqual(tokens);
  });

  it("returns null when nothing is stored", () => {
    expect(loadTokens()).toBeNull();
  });

  it("ignores corrupt or incomplete payloads", () => {
    window.localStorage.setItem("sentinel.tokens", "{not-json");
    expect(loadTokens()).toBeNull();

    window.localStorage.setItem("sentinel.tokens", JSON.stringify({ access: "only" }));
    expect(loadTokens()).toBeNull();
  });

  it("clears stored tokens", () => {
    saveTokens(tokens);

    clearTokens();

    expect(loadTokens()).toBeNull();
  });
});
