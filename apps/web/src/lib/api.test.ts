import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClient, ApiError } from "./api";

function jsonResponse(body: unknown, status = 200): Response {
  return {
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  } as Response;
}

const authBody = {
  user: { id: 1, email: "ada@example.com" },
  tokens: { access: "access-token", refresh: "refresh-token" },
};

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ApiClient", () => {
  it("posts login credentials as JSON", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse(authBody));
    vi.stubGlobal("fetch", fetchMock);

    const result = await new ApiClient("http://api.test").login(
      "ada@example.com",
      "secret",
    );

    expect(result.tokens.access).toBe("access-token");
    const [url, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("http://api.test/api/v1/auth/login/");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual({
      email: "ada@example.com",
      password: "secret",
    });
  });

  it("attaches the bearer token to authenticated calls", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ id: 1 }));
    vi.stubGlobal("fetch", fetchMock);

    await new ApiClient("http://api.test", "abc123").wallet();

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.headers).toMatchObject({ Authorization: "Bearer abc123" });
  });

  it("sends the idempotency key when transferring", async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ id: 9 }));
    vi.stubGlobal("fetch", fetchMock);

    await new ApiClient("http://api.test", "abc123").transfer(
      { recipient_email: "grace@example.com", amount: "10.00" },
      "key-1",
    );

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(init.headers).toMatchObject({
      "Idempotency-Key": "key-1",
      Authorization: "Bearer abc123",
    });
  });

  it("normalises API errors with status and code", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        jsonResponse(
          { detail: "Insufficient funds for this transfer.", code: "insufficient_funds" },
          422,
        ),
      ),
    );

    const promise = new ApiClient("http://api.test", "abc").transfer(
      { recipient_email: "grace@example.com", amount: "999.00" },
      "key-2",
    );

    await expect(promise).rejects.toMatchObject({
      name: "ApiError",
      status: 422,
      code: "insufficient_funds",
      message: "Insufficient funds for this transfer.",
    });
  });

  it("wraps network failures in a friendly ApiError", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("offline")));

    const promise = new ApiClient("http://api.test").wallet();

    await expect(promise).rejects.toBeInstanceOf(ApiError);
    await expect(promise).rejects.toMatchObject({
      status: 0,
      message: "Cannot reach the API. Is the server running?",
    });
  });
});
