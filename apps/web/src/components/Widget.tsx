import { useQueryErrorResetBoundary } from "@tanstack/react-query";
import { CatchBoundary } from "@tanstack/react-router";
import { Skeleton } from "@workspace/ui/components/skeleton";
import { cn } from "@workspace/ui/lib/utils";
import { Suspense, type ReactNode } from "react";

import { ErrorState } from "./ErrorState";

/** Loading and error handling for one box, so one failing report never blanks the page around it. */
export function WidgetBoundary({ name, fallback, children }: { name: string; fallback: ReactNode; children: ReactNode }) {
  const { reset: resetQueries } = useQueryErrorResetBoundary();
  return (
    <CatchBoundary
      getResetKey={() => name}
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
      <Suspense fallback={fallback}>{children}</Suspense>
    </CatchBoundary>
  );
}

interface Props {
  title: string;
  description?: string;
  action?: ReactNode;
  children: ReactNode;
  className?: string;
  /** Match the loaded height so the page does not jump. */
  skeletonClassName?: string;
}

export function Widget({ title, description, action, children, className, skeletonClassName }: Props) {
  return (
    <section aria-label={title} className={cn("glass min-w-0 rounded-2xl p-5", className)}>
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <div>
          <h2 className="text-sm font-semibold tracking-tight">{title}</h2>
          {description ? <p className="mt-0.5 text-xs text-muted-foreground">{description}</p> : null}
        </div>
        {action ? <div className="shrink-0 text-sm">{action}</div> : null}
      </div>
      <WidgetBoundary name={title} fallback={<Skeleton aria-label={`Loading ${title}`} className={cn("h-24 w-full", skeletonClassName)} />}>
        {children}
      </WidgetBoundary>
    </section>
  );
}
