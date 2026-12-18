import { MutationCache, QueryCache, QueryClient } from "@tanstack/react-query";
import { ApiError } from "@workspace/api-client";
import { toast } from "sonner";

const STALE_LIST_MS = 30_000;

// 422 is shown on the form's fields and 401 is handled by the API client, so neither toasts.
function notify(error: unknown, isMutation: boolean): void {
  if (!(error instanceof ApiError)) {
    if (isMutation) toast.error("Something went wrong. Please try again.");
    return;
  }
  if (error.status === 403) toast.error("You do not have permission to do this.");
  else if (isMutation && error.status !== 401 && error.status !== 422) toast.error(error.message);
}

// Never persisted: the cache holds financial data from several tenants.
export function createQueryClient(): QueryClient {
  return new QueryClient({
    queryCache: new QueryCache({
      onError: (error) => {
        notify(error, false);
      },
    }),
    mutationCache: new MutationCache({
      onError: (error) => {
        notify(error, true);
      },
    }),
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
