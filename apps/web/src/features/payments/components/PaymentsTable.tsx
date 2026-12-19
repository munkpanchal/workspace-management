import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";

import { paymentsQuery } from "../queries";
import { METHOD_LABELS, type PaymentSearch } from "../schemas";

export function PaymentsTable({ orgId, search, onCursor }: { orgId: string; search: PaymentSearch; onCursor: (cursor: string | undefined) => void }) {
  const { data, isFetching } = useSuspenseQuery(paymentsQuery(orgId, search));
  if (data.items.length === 0 && !search.cursor) {
    return <EmptyState title="No payments yet" description="Record a payment when money arrives, then apply it to invoices." />;
  }
  return (
    <div className="space-y-4" aria-busy={isFetching}>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Received</TableHead>
            <TableHead>Client</TableHead>
            <TableHead>Method</TableHead>
            <TableHead>Reference</TableHead>
            <TableHead className="text-right">Amount</TableHead>
            <TableHead className="text-right">Unapplied</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.items.map((p) => (
            <TableRow key={p.id}>
              <TableCell>
                <Link to="/orgs/$orgId/payments/$paymentId" params={{ orgId, paymentId: p.id }} className="text-primary underline-offset-4 hover:underline">
                  {p.received_on}
                </Link>
              </TableCell>
              <TableCell>{p.client_name}</TableCell>
              <TableCell>{METHOD_LABELS[p.method]}</TableCell>
              <TableCell>{p.reference}</TableCell>
              <TableCell className="text-right"><Money paise={p.amount_paise} /></TableCell>
              <TableCell className="text-right"><Money paise={p.unapplied_paise} /></TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="flex gap-2">
        {search.cursor ? <Button variant="outline" size="sm" onClick={() => { onCursor(undefined); }}>First page</Button> : null}
        {data.next_cursor ? <Button variant="outline" size="sm" onClick={() => { onCursor(data.next_cursor ?? undefined); }}>Next</Button> : null}
      </div>
    </div>
  );
}
