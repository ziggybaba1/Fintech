import type { TokenPair } from "./types";

const STORAGE_KEY = "sentinel.tokens";

export function loadTokens(): TokenPair | null {
  if (typeof window === "undefined") {
    return null;
  }

  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) {
      return null;
    }
    const parsed: unknown = JSON.parse(raw);
    if (
      typeof parsed === "object" &&
      parsed !== null &&
      typeof (parsed as TokenPair).access === "string" &&
      typeof (parsed as TokenPair).refresh === "string"
    ) {
      return parsed as TokenPair;
    }
  } catch {
    // Corrupt storage is treated as "logged out".
  }
  return null;
}

export function saveTokens(tokens: TokenPair): void {
  window.localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
}

export function clearTokens(): void {
  window.localStorage.removeItem(STORAGE_KEY);
}
