import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";
import { StatusBadge } from "@/components/StatusBadge";
import { formatBps } from "@/lib/money";

import { retainersQuery } from "../queries";
import type { RetainerSearch } from "../schemas";

const STATUSES = ["active", "paused", "ended"] as const;

export function RetainersTable({ orgId, search, onSearchChange }: { orgId: string; search: RetainerSearch; onSearchChange: (patch: RetainerSearch) => void }) {
  const { data } = useSuspenseQuery(retainersQuery(orgId, search));
  return (
    <div className="space-y-4">
      <div className="flex gap-2">
        {STATUSES.map((s) => (
          <Button
            key={s}
            size="sm"
            variant={search.status === s ? "default" : "outline"}
            aria-pressed={search.status === s}
            onClick={() => { onSearchChange({ status: search.status === s ? undefined : s }); }}
          >
            {s}
          </Button>
        ))}
      </div>
      {data.items.length === 0 ? (
        <EmptyState title="No retainers" description="A retainer drafts one invoice per month, on its billing day." />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Title</TableHead>
              <TableHead>Client</TableHead>
              <TableHead className="text-right">Monthly</TableHead>
              <TableHead className="text-right">GST</TableHead>
              <TableHead className="text-right">Billing day</TableHead>
              <TableHead>Status</TableHead>
              <TableHead className="text-right">Billed</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((r) => (
              <TableRow key={r.id}>
                <TableCell>
                  <Link to="/orgs/$orgId/retainers/$retainerId" params={{ orgId, retainerId: r.id }} className="text-primary underline-offset-4 hover:underline">
                    {r.title}
                  </Link>
                </TableCell>
                <TableCell>{r.client_name}</TableCell>
                <TableCell className="text-right"><Money paise={r.monthly_amount_paise} /></TableCell>
                <TableCell className="text-right">{formatBps(r.gst_rate_bps)}</TableCell>
                <TableCell className="text-right tabular-nums">{r.billing_day}</TableCell>
                <TableCell><StatusBadge status={r.status} /></TableCell>
                <TableCell className="text-right tabular-nums">{r.periods_billed}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
