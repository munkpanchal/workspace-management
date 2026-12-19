import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";

import { agingQuery } from "./queries";

const BUCKETS = [
  ["current", "Not due"],
  ["d1_30", "1-30 days"],
  ["d31_60", "31-60"],
  ["d61_90", "61-90"],
  ["d90_plus", "Over 90"],
] as const;

export function AgingReport({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(agingQuery(orgId));
  if (data.clients.length === 0) {
    return <EmptyState title="Nothing outstanding" description="Every issued invoice is settled." />;
  }
  return (
    <div className="space-y-6">
      <p className="text-sm text-muted-foreground">As of {data.as_of}. Days are counted from each invoice&apos;s due date.</p>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Client</TableHead>
            {BUCKETS.map(([, label]) => <TableHead key={label} className="text-right">{label}</TableHead>)}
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
              {BUCKETS.map(([key]) => <TableCell key={key} className="text-right"><Money paise={c[key]} /></TableCell>)}
              <TableCell className="text-right font-semibold"><Money paise={c.total} /></TableCell>
            </TableRow>
          ))}
          <TableRow>
            <TableCell className="font-semibold">All clients</TableCell>
            {BUCKETS.map(([key]) => <TableCell key={key} className="text-right font-semibold"><Money paise={data.totals[key]} /></TableCell>)}
            <TableCell className="text-right font-semibold"><Money paise={data.totals.total} /></TableCell>
          </TableRow>
        </TableBody>
      </Table>
      {data.clients.map((c) => (
        <section key={c.client_id} aria-label={`${c.client_name} invoices`}>
          <h2 className="mb-2 font-semibold">{c.client_name}</h2>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Invoice</TableHead>
                <TableHead>Due</TableHead>
                <TableHead className="text-right">Days overdue</TableHead>
                <TableHead className="text-right">Outstanding</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {c.invoices.map((i) => (
                <TableRow key={i.invoice_id}>
                  <TableCell>
                    <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: i.invoice_id }} className="text-primary underline-offset-4 hover:underline">
                      {i.number}
                    </Link>
                  </TableCell>
                  <TableCell>{i.due_date}</TableCell>
                  <TableCell className="text-right tabular-nums">{i.days_overdue}</TableCell>
                  <TableCell className="text-right"><Money paise={i.outstanding_paise} /></TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        </section>
      ))}
    </div>
  );
}
