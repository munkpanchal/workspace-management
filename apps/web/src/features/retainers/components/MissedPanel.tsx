import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";


import { usePeriodActions } from "../mutations";
import { missedQuery } from "../queries";
import { periodLabel } from "../schemas";

/** Months older than the 3-month catch-up window. The daily task never drafts these on its own. */
export function MissedPanel({ orgId, canWrite }: { orgId: string; canWrite: boolean }) {
  const { data } = useSuspenseQuery(missedQuery(orgId));
  const { bill, skip } = usePeriodActions(orgId);
  if (data.items.length === 0) return null;
  const busy = bill.isPending || skip.isPending;
  return (
    <section aria-labelledby="missed" className="mb-6 rounded-md border border-amber-500/50 bg-amber-500/5 p-4">
      <h2 id="missed" className="font-semibold">Months that were never billed</h2>
      <p className="mb-3 text-sm text-muted-foreground">
        These are older than the three months the daily task catches up on. Bill each one, or skip it if it should not be billed.
      </p>
      <ul className="space-y-2">
        {data.items.map((m) => (
          <li key={`${m.retainer_id}-${m.period_start}`} className="flex flex-wrap items-center gap-3 text-sm">
            <Link to="/orgs/$orgId/retainers/$retainerId" params={{ orgId, retainerId: m.retainer_id }} className="text-primary underline-offset-4 hover:underline">
              {m.retainer_title}
            </Link>
            <span className="text-muted-foreground">{m.client_name}</span>
            <span>{periodLabel(m.period_start)}</span>
            {canWrite ? (
              <span className="ml-auto flex gap-2">
                <Button size="sm" disabled={busy} onClick={() => { bill.mutate({ retainerId: m.retainer_id, period: m.period_start }); }}>
                  Bill now
                </Button>
                <Button size="sm" variant="outline" disabled={busy} onClick={() => { skip.mutate({ retainerId: m.retainer_id, period: m.period_start }); }}>
                  Skip
                </Button>
              </span>
            ) : null}
          </li>
        ))}
      </ul>
    </section>
  );
}

