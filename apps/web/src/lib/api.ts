import type {
  AuthResponse,
  LedgerEntry,
  Paginated,
  RegisterInput,
  Transfer,
  TransferInput,
  User,
  Wallet,
} from "./types";

export const DEFAULT_API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;
  readonly code?: string;

  constructor(status: number, message: string, code?: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
  }
}

type RequestOptions = {
  method?: "GET" | "POST" | "PATCH";
  body?: unknown;
  headers?: Record<string, string>;
};

/**
 * Thin, fully typed wrapper around the versioned REST API.
 * One responsibility: transport + error normalisation.
 */
export class ApiClient {
  constructor(
    private readonly baseUrl: string = DEFAULT_API_URL,
    private readonly accessToken?: string,
  ) {}

  private async request<T>(path: string, options: RequestOptions = {}): Promise<T> {
    const headers: Record<string, string> = {
      Accept: "application/json",
      ...options.headers,
    };
    if (options.body !== undefined) {
      headers["Content-Type"] = "application/json";
    }
    if (this.accessToken) {
      headers.Authorization = `Bearer ${this.accessToken}`;
    }

    let response: Response;
    try {
      response = await fetch(`${this.baseUrl.replace(/\/$/, "")}${path}`, {
        method: options.method ?? "GET",
        headers,
        body: options.body === undefined ? undefined : JSON.stringify(options.body),
      });
    } catch {
      throw new ApiError(0, "Cannot reach the API. Is the server running?");
    }

    if (!response.ok) {
      let payload: { detail?: string; code?: string } | null = null;
      try {
        payload = (await response.json()) as { detail?: string; code?: string };
      } catch {
        // Non-JSON error bodies are handled by the fallback message.
      }
      throw new ApiError(
        response.status,
        payload?.detail ?? `Request failed with status ${response.status}.`,
        payload?.code,
      );
    }

    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  }

  login(email: string, password: string): Promise<AuthResponse> {
    return this.request<AuthResponse>("/api/v1/auth/login/", {
      method: "POST",
      body: { email, password },
    });
  }

  register(input: RegisterInput): Promise<AuthResponse> {
    return this.request<AuthResponse>("/api/v1/auth/register/", {
      method: "POST",
      body: input,
    });
  }

  me(): Promise<User> {
    return this.request<User>("/api/v1/profile/");
  }

  wallet(): Promise<Wallet> {
    return this.request<Wallet>("/api/v1/wallets/me/");
  }

  transactions(): Promise<Paginated<LedgerEntry>> {
    return this.request<Paginated<LedgerEntry>>("/api/v1/transactions/");
  }

  transfer(input: TransferInput, idempotencyKey: string): Promise<Transfer> {
    return this.request<Transfer>("/api/v1/transfers/", {
      method: "POST",
      body: input,
      headers: { "Idempotency-Key": idempotencyKey },
    });
  }

  topUp(amount: string): Promise<Wallet> {
    return this.request<Wallet>("/api/v1/wallets/me/top-up/", {
      method: "POST",
      body: { amount },
    });
  }
}

export function createApiClient(accessToken?: string): ApiClient {
  return new ApiClient(DEFAULT_API_URL, accessToken);
}
