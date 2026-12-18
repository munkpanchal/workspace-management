import type { components } from "@workspace/api-client";

import { authStore } from "./auth-store";
import { env } from "./env";

type AuthResponse = components["schemas"]["AuthResponse"];

// Plain fetch on purpose: the typed client would route a 401 back into this function.
let inflight: Promise<string | null> | null = null;

/** Single-flight: concurrent callers (route guard, API 401s) share one rotation. */
export function refreshSession(): Promise<string | null> {
  inflight ??= (async () => {
    try {
      const res = await fetch(`${env.apiBaseUrl}/api/v1/auth/refresh`, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-Requested-With": "fetch" },
      });
      if (!res.ok) {
        authStore.setToken(null);
        return null;
      }
      const body = (await res.json()) as AuthResponse;
      authStore.setToken(body.access_token);
      return body.access_token;
    } catch {
      authStore.setToken(null);
      return null;
    }
  })().finally(() => {
    inflight = null;
  });
  return inflight;
}

let bootstrap: Promise<void> | null = null;

/** On first load, trade the refresh cookie for an access token before protected routes render. */
export function bootstrapAuth(): Promise<void> {
  bootstrap ??= (async () => {
    if (authStore.getStatus() === "unknown") await refreshSession();
  })();
  return bootstrap;
}

export function resetBootstrapForTests(): void {
  bootstrap = null;
}
