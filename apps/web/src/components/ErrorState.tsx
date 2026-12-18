import { ApiError } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const api = error instanceof ApiError ? error : null;
  const message =
    api?.status === 403
      ? "You do not have permission to view this."
      : api && api.status < 500
        ? api.message
        : "Something went wrong on our side.";
  return (
    <div role="alert" className="space-y-3 rounded-lg border p-6">
      <p className="font-medium">{message}</p>
      {api?.requestId ? (
        <p className="text-xs text-muted-foreground">Reference: {api.requestId}</p>
      ) : null}
      {onRetry ? (
        <Button variant="outline" size="sm" onClick={onRetry}>
          Try again
        </Button>
      ) : null}
    </div>
  );
}
