import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";
import { invoicesQuery } from "@/features/invoices/queries";
import { useIssueInvoice } from "@/features/invoices/mutations";

export const reviewFilters = { status: "draft", from_retainer: true } as const;

export function ReviewInbox({ orgId, canIssue }: { orgId: string; canIssue: boolean }) {
  const { data } = useSuspenseQuery(invoicesQuery(orgId, reviewFilters, 100));
  if (data.items.length === 0) {
    return <EmptyState title="Nothing to review" description="Drafts made by retainers show up here until you issue them." />;
  }
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Client</TableHead>
          <TableHead>Created</TableHead>
          <TableHead className="text-right">Total</TableHead>
          <TableHead><span className="sr-only">Actions</span></TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.items.map((i) => (
          <ReviewRow key={i.id} orgId={orgId} canIssue={canIssue} invoice={i} />
        ))}
      </TableBody>
    </Table>
  );
}

function ReviewRow({ orgId, canIssue, invoice }: { orgId: string; canIssue: boolean; invoice: { id: string; client_name: string; created_at: string; total_paise: number } }) {
  const issue = useIssueInvoice(orgId, invoice.id);
  return (
    <TableRow>
      <TableCell>{invoice.client_name}</TableCell>
      <TableCell>{invoice.created_at.slice(0, 10)}</TableCell>
      <TableCell className="text-right"><Money paise={invoice.total_paise} /></TableCell>
      <TableCell className="text-right">
        <span className="flex justify-end gap-2">
          <Button size="sm" variant="outline" asChild>
            <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: invoice.id }}>Review</Link>
          </Button>
          {canIssue ? (
            <ConfirmDialog
              trigger={<Button size="sm" disabled={issue.isPending}>{issue.isPending ? "Issuing..." : "Issue"}</Button>}
              title="Issue this invoice?"
              description="Issuing assigns the next invoice number and locks this invoice. Later corrections need a credit note."
              confirmLabel="Issue invoice"
              onConfirm={() => { issue.mutate(); }}
            />
          ) : null}
        </span>
      </TableCell>
    </TableRow>
  );
}
