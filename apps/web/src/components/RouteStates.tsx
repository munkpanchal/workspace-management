import { useQueryErrorResetBoundary } from "@tanstack/react-query";
import { Link, useRouter, type ErrorComponentProps } from "@tanstack/react-router";
import { ApiError } from "@workspace/api-client";
import { Skeleton } from "@workspace/ui/components/skeleton";

import { ErrorState } from "./ErrorState";

export function RoutePending() {
  return (
    <div className="space-y-3 p-8" aria-busy="true" aria-label="Loading">
      <Skeleton className="h-6 w-48" />
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

export function NotFoundView() {
  return (
    <div className="space-y-3 p-8">
      <h1 className="text-xl font-semibold">Not found</h1>
      <p className="text-sm text-muted-foreground">This page does not exist or you do not have access to it.</p>
      <Link to="/orgs" className="text-sm text-primary underline-offset-4 hover:underline">
        Back to your organizations
      </Link>
    </div>
  );
}

export function RouteError({ error }: ErrorComponentProps) {
  const router = useRouter();
  const { reset } = useQueryErrorResetBoundary();
  if (error instanceof ApiError && error.status === 404) return <NotFoundView />;
  return (
    <div className="p-8">
      <ErrorState
        error={error}
        onRetry={() => {
          reset();
          void router.invalidate();
        }}
      />
    </div>
  );
}
