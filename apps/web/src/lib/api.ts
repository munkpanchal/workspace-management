import { createApiClient } from "@workspace/api-client";

import { env } from "./env";
import { authStore } from "./auth-store";

export const api = createApiClient({
  baseUrl: env.apiBaseUrl,
  getToken: authStore.getToken,
  // The refresh endpoint arrives in Phase 1; until then there is no session to renew.
  refresh: () => Promise.resolve(null),
  onAuthFailure: () => {
    authStore.setToken(null);
  },
});
