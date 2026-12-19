import { useQueryErrorResetBoundary } from "@tanstack/react-query";
import { CatchBoundary } from "@tanstack/react-router";
import { Skeleton } from "@workspace/ui/components/skeleton";
import { Suspense, type ReactNode } from "react";

import { ErrorState } from "./ErrorState";

/** Each widget has its own boundary, so one failing report never blanks the page around it. */
export function Widget({ title, children, className }: { title: string; children: ReactNode; className?: string }) {
  const { reset: resetQueries } = useQueryErrorResetBoundary();
  return (
    <section aria-label={title} className={`rounded-lg border p-4 ${className ?? ""}`}>
      <h2 className="mb-3 text-sm font-semibold">{title}</h2>
      <CatchBoundary
        getResetKey={() => title}
        errorComponent={({ error, reset }) => (
          <ErrorState
            error={error}
            onRetry={() => {
              resetQueries();
              reset();
            }}
          />
        )}
      >
        <Suspense fallback={<Skeleton aria-label={`Loading ${title}`} className="h-24 w-full" />}>{children}</Suspense>
      </CatchBoundary>
    </section>
  );
}
