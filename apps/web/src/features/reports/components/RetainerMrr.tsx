import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";

import { retainerReportQuery } from "../queries";

export function RetainerMrr({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(retainerReportQuery(orgId));
  return (
    <div className="space-y-3">
      <p>
        <span className="text-2xl font-semibold"><Money paise={data.mrr_paise} /></span>
        <span className="ml-2 text-sm text-muted-foreground">
          a month from {data.active_count} active {data.active_count === 1 ? "retainer" : "retainers"}
          {data.paused_count > 0 ? `, ${String(data.paused_count)} paused (not counted)` : ""}
        </span>
      </p>
      {data.items.length === 0 ? (
        <EmptyState title="No active retainers" />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Retainer</TableHead>
              <TableHead>Client</TableHead>
              <TableHead className="text-right">Monthly</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {data.items.map((r) => (
              <TableRow key={r.retainer_id}>
                <TableCell>
                  <Link to="/orgs/$orgId/retainers/$retainerId" params={{ orgId, retainerId: r.retainer_id }} className="text-primary underline-offset-4 hover:underline">
                    {r.title}
                  </Link>
                </TableCell>
                <TableCell>{r.client_name}</TableCell>
                <TableCell className="text-right"><Money paise={r.monthly_amount_paise} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </div>
  );
}
