import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";
import { SearchBox } from "@/components/SearchBox";
import { StatusBadge } from "@/components/StatusBadge";
import { can, type Role } from "@/lib/permissions";

import { invoicesQuery } from "../queries";
import type { InvoiceSearch } from "../schemas";

type Summary = components["schemas"]["InvoiceSummary"];
const STATUSES = ["draft", "issued", "void"] as const;

export function InvoicesTable({
  orgId,
  role,
  search,
  onSearchChange,
}: {
  orgId: string;
  role: Role;
  search: InvoiceSearch;
  onSearchChange: (patch: Partial<InvoiceSearch>) => void;
}) {
  const { data, isFetching } = useSuspenseQuery(invoicesQuery(orgId, search));
  const filtered = search.status !== undefined || search.q !== undefined || search.client_id !== undefined;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SearchBox label="Search by invoice number" value={search.q} onSearch={(q) => { onSearchChange({ q, cursor: undefined }); }} />
        {STATUSES.map((s) => (
          <Button
            key={s}
            size="sm"
            variant={search.status === s ? "secondary" : "outline"}
            aria-pressed={search.status === s}
            onClick={() => { onSearchChange({ status: search.status === s ? undefined : s, cursor: undefined }); }}
          >
            {s}
          </Button>
        ))}
      </div>
      {data.items.length === 0 && search.cursor === undefined ? (
        <EmptyState
          title={filtered ? "No invoices match" : "No invoices yet"}
          description={filtered ? "Try a different search or clear the filters." : "Create a draft, review it, then issue it to get its number."}
          action={
            !filtered && can(role, "invoice:write") ? (
              <Button asChild><Link to="/orgs/$orgId/invoices/new" params={{ orgId }}>New invoice</Link></Button>
            ) : undefined
          }
        />
      ) : (
        <div aria-busy={isFetching} className="space-y-3">
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Number</TableHead>
                <TableHead>Client</TableHead>
                <TableHead>Issued</TableHead>
                <TableHead>Due</TableHead>
                <TableHead>Status</TableHead>
                <TableHead className="text-right">Total</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((i) => <Row key={i.id} orgId={orgId} invoice={i} />)}
            </TableBody>
          </Table>
          <div className="flex justify-between text-sm text-muted-foreground">
            <span>{search.cursor ? "Use the browser's back button to return to the previous page." : ""}</span>
            <Button
              variant="outline"
              size="sm"
              disabled={data.next_cursor === null}
              onClick={() => { onSearchChange({ cursor: data.next_cursor ?? undefined }); }}
            >
              Next
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}

function Row({ orgId, invoice }: { orgId: string; invoice: Summary }) {
  return (
    <TableRow>
      <TableCell>
        <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: invoice.id }} className="font-medium text-primary underline-offset-4 hover:underline">
          {invoice.number ?? "Draft"}
        </Link>
      </TableCell>
      <TableCell>{invoice.client_name}</TableCell>
      <TableCell>{invoice.issue_date ?? ""}</TableCell>
      <TableCell>{invoice.due_date ?? ""}</TableCell>
      <TableCell><StatusBadge status={invoice.status} /></TableCell>
      <TableCell className="text-right"><Money paise={invoice.total_paise} /></TableCell>
    </TableRow>
  );
}
