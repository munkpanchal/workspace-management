import { ApiError } from "@workspace/api-client";
import { QueryClient } from "@tanstack/react-query";

const STALE_LIST_MS = 30_000;

// Never persisted: the cache holds financial data from several tenants.
export function createQueryClient(): QueryClient {
  return new QueryClient({
    defaultOptions: {
      queries: {
        staleTime: STALE_LIST_MS,
        retry: (failureCount, error) =>
          !(error instanceof ApiError && error.status >= 400 && error.status < 500) &&
          failureCount < 2,
      },
      mutations: { retry: 0 },
    },
  });
}

export const queryClient = createQueryClient();
