import { createApiClient } from "@workspace/api-client";

import { authStore } from "./auth-store";
import { env } from "./env";
import { refreshSession } from "./session";

export const api = createApiClient({
  baseUrl: env.apiBaseUrl,
  getToken: authStore.getToken,
  refresh: refreshSession,
  onAuthFailure: () => {
    authStore.setToken(null);
  },
});
