import { useQueryErrorResetBoundary, useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, useRouter, type ErrorComponentProps } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { healthQuery } from "@/features/health/queries";

function Home() {
  const { data } = useSuspenseQuery(healthQuery);
  return (
    <main className="mx-auto max-w-xl space-y-4 p-8">
      <h1 className="text-xl font-semibold">Agency</h1>
      <p className="text-sm text-muted-foreground">
        API status: <span data-testid="api-status">{data.status}</span>
      </p>
      <Button>Ready</Button>
    </main>
  );
}

function ErrorView({ error }: ErrorComponentProps) {
  const router = useRouter();
  const { reset } = useQueryErrorResetBoundary();
  return (
    <div className="space-y-3 p-8" role="alert">
      <p className="text-sm">Could not reach the API: {error instanceof Error ? error.message : "unknown error"}</p>
      <Button
        variant="outline"
        onClick={() => {
          reset();
          void router.invalidate();
        }}
      >
        Retry
      </Button>
    </div>
  );
}

export const Route = createFileRoute("/")({
  // Query 5.108 deprecates ensureQueryData in favor of queryClient.query.
  loader: ({ context }) => context.queryClient.query(healthQuery),
  pendingComponent: () => <p className="p-8 text-sm text-muted-foreground">Loading...</p>,
  errorComponent: ErrorView,
  component: Home,
});
