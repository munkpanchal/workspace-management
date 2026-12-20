import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";

import { revenueQuery } from "../queries";

export const monthLabel = (iso: string) => {
  const [y = "", m = "1"] = iso.split("-");
  return `${["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(m) - 1] ?? m} ${y.slice(2)}`;
};

/** Taxable value by client and issue month, net of credit notes. GST is never revenue. */
export function RevenueTable({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(revenueQuery(orgId));
  if (data.clients.length === 0) {
    return <EmptyState title="No revenue yet" description="Issued invoices in the last twelve months appear here." />;
  }
  return (
    <div className="overflow-x-auto">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Client</TableHead>
            {data.months.map((m) => <TableHead key={m} className="text-right">{monthLabel(m)}</TableHead>)}
            <TableHead className="text-right">Total</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.clients.map((c) => (
            <TableRow key={c.client_id}>
              <TableCell>
                <Link to="/orgs/$orgId/clients/$clientId" params={{ orgId, clientId: c.client_id }} className="text-primary underline-offset-4 hover:underline">
                  {c.client_name}
                </Link>
              </TableCell>
              {c.by_month.map((v, i) => <TableCell key={data.months[i]} className="text-right">{v === 0 ? "" : <Money paise={v} />}</TableCell>)}
              <TableCell className="text-right font-semibold"><Money paise={c.total_paise} /></TableCell>
            </TableRow>
          ))}
          <TableRow>
            <TableCell className="font-semibold">All clients</TableCell>
            {data.totals_by_month.map((v, i) => <TableCell key={data.months[i]} className="text-right font-semibold"><Money paise={v} /></TableCell>)}
            <TableCell className="text-right font-semibold"><Money paise={data.total_paise} /></TableCell>
          </TableRow>
        </TableBody>
      </Table>
    </div>
  );
}
