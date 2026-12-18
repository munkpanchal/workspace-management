import createClient, { type Middleware } from "openapi-fetch";

import type { paths } from "./schema";

export type { paths, components } from "./schema";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
    readonly details: unknown,
    readonly requestId: string | null,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export interface ApiClientOptions {
  baseUrl?: string;
  /** Reads the in-memory access token. */
  getToken: () => string | null;
  /** Obtains a new access token, or null when the session is gone. */
  refresh: () => Promise<string | null>;
  /** Called when refresh fails, so the app can drop the session. */
  onAuthFailure: () => void;
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string; details?: unknown; request_id?: string | null };
}

export async function toApiError(res: Response): Promise<ApiError> {
  let body: ErrorEnvelope = {};
  try {
    body = (await res.clone().json()) as ErrorEnvelope;
  } catch {
    // Non-JSON error body (for example a proxy page): fall back to the status.
  }
  const e = body.error;
  return new ApiError(
    res.status,
    e?.code ?? `http_${res.status}`,
    e?.message ?? res.statusText,
    e?.details ?? null,
    e?.request_id ?? res.headers.get("x-request-id"),
  );
}

export function createApiClient(opts: ApiClientOptions) {
  // Concurrent 401s share one refresh call.
  let inflight: Promise<string | null> | null = null;
  const refreshOnce = (): Promise<string | null> => {
    inflight ??= opts.refresh().finally(() => {
      inflight = null;
    });
    return inflight;
  };

  // Bodies are consumed on send, so keep a copy to retry once.
  const retryable = new WeakMap<Request, Request>();

  const middleware: Middleware = {
    onRequest({ request }) {
      retryable.set(request, request.clone());
      const token = opts.getToken();
      if (token) request.headers.set("Authorization", `Bearer ${token}`);
      return request;
    },
    async onResponse({ request, response }) {
      // Auth endpoints answer 401 for bad credentials or a dead session: refreshing would loop.
      const isAuthCall = new URL(request.url).pathname.startsWith("/api/v1/auth/");
      if (response.status === 401 && !isAuthCall && !request.headers.has("X-Retried")) {
        const copy = retryable.get(request);
        const token = await refreshOnce();
        if (token && copy) {
          copy.headers.set("Authorization", `Bearer ${token}`);
          copy.headers.set("X-Retried", "1");
          const retried = await fetch(copy);
          if (retried.ok) return retried;
          throw await toApiError(retried);
        }
        opts.onAuthFailure();
      }
      if (!response.ok) throw await toApiError(response);
      return response;
    },
  };

  const client = createClient<paths>({
    baseUrl: opts.baseUrl ?? "",
    // Resolve fetch per call so test doubles (MSW) installed after creation still apply.
    fetch: (request) => globalThis.fetch(request),
  });
  client.use(middleware);
  return client;
}

export type ApiClient = ReturnType<typeof createApiClient>;
