import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Money } from "@/components/Money";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { formatBps } from "@/lib/money";
import { can, type Role } from "@/lib/permissions";

import { BalancePanel } from "@/features/payments/components/BalancePanel";
import { CreditNotes } from "@/features/payments/components/CreditNotes";

import { useDeleteInvoice, useDownloadPdf, useIssueInvoice } from "../mutations";
import { DraftPreview } from "./DraftPreview";
import { InvoiceActions } from "./InvoiceActionsBar";
import { TotalsSummary } from "./TotalsSummary";

type Invoice = components["schemas"]["InvoiceOut"];

export function InvoiceDetail({
  orgId,
  invoice,
  role,
  clientEmail,
  onDeleted,
}: {
  orgId: string;
  invoice: Invoice;
  role: Role;
  clientEmail: string;
  onDeleted: () => void;
}) {
  const issue = useIssueInvoice(orgId, invoice.id);
  const remove = useDeleteInvoice(orgId, invoice.id);
  const pdf = useDownloadPdf(orgId, invoice.id);
  const isDraft = invoice.status === "draft";
  const title = invoice.number ?? "Draft invoice";

  return (
    <>
      <PageHeader
        title={title}
        description={invoice.client_name}
        actions={
          <>
            <StatusBadge status={invoice.status} />
            {!isDraft ? (
              <Button variant="outline" disabled={pdf.isPending} onClick={() => { pdf.mutate(); }}>
                {pdf.isPending ? "Preparing PDF..." : "Download PDF"}
              </Button>
            ) : null}
            {isDraft ? <DraftPreview orgId={orgId} invoiceId={invoice.id} /> : null}
            {isDraft && can(role, "invoice:write") ? (
              <>
                <Button variant="outline" asChild>
                  <Link to="/orgs/$orgId/invoices/$invoiceId/edit" params={{ orgId, invoiceId: invoice.id }}>Edit</Link>
                </Button>
                <ConfirmDialog
                  trigger={<Button variant="outline">Delete</Button>}
                  title="Delete this draft?"
                  description="The draft and its lines are removed permanently. Drafts have no number, so nothing is lost from your sequence."
                  confirmLabel="Delete draft"
                  onConfirm={() => { remove.mutate(undefined, { onSuccess: onDeleted }); }}
                />
              </>
            ) : null}
            {isDraft && can(role, "invoice:issue") ? (
              <ConfirmDialog
                trigger={<Button disabled={issue.isPending}>{issue.isPending ? "Issuing..." : "Issue"}</Button>}
                title="Issue this invoice?"
                description="Issuing assigns the next invoice number and locks this invoice. Later corrections need a credit note."
                confirmLabel="Issue invoice"
                onConfirm={() => { issue.mutate(); }}
              />
            ) : null}
            <InvoiceActions orgId={orgId} invoice={invoice} role={role} clientEmail={clientEmail} />
          </>
        }
      />
      {invoice.status === "void" ? (
        <p role="status" className="mb-4 rounded-md border border-destructive/40 bg-destructive/5 p-3 text-sm">
          Voided. Reason: {invoice.void_reason}
        </p>
      ) : null}
      <BalancePanel orgId={orgId} invoice={invoice} canRecord={can(role, "payment:write")} />
      <dl className="mb-6 grid max-w-3xl gap-x-8 gap-y-3 text-sm sm:grid-cols-4">
        <Item label="Client">
          <Link to="/orgs/$orgId/clients/$clientId" params={{ orgId, clientId: invoice.client_id }} className="text-primary underline-offset-4 hover:underline">
            {invoice.client_name}
          </Link>
        </Item>
        <Item label="Issue date">{invoice.issue_date}</Item>
        <Item label="Due date">{invoice.due_date}</Item>
        <Item label="Place of supply">{invoice.place_of_supply_state_code}</Item>
      </dl>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>#</TableHead>
            <TableHead>Description</TableHead>
            <TableHead>SAC</TableHead>
            <TableHead className="text-right">Qty</TableHead>
            <TableHead className="text-right">Rate</TableHead>
            <TableHead className="text-right">GST</TableHead>
            <TableHead className="text-right">Taxable</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {invoice.lines.map((l) => (
            <TableRow key={l.id}>
              <TableCell>{l.line_no}</TableCell>
              <TableCell>{l.description}</TableCell>
              <TableCell>{l.sac_code ?? ""}</TableCell>
              <TableCell className="text-right tabular-nums">{Number(l.quantity)}</TableCell>
              <TableCell className="text-right"><Money paise={l.unit_price_paise} /></TableCell>
              <TableCell className="text-right">{formatBps(l.gst_rate_bps)}</TableCell>
              <TableCell className="text-right"><Money paise={l.taxable_paise} /></TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="mt-6">
        <TotalsSummary
          mode={invoice.tax_mode}
          totals={{
            subtotal: invoice.subtotal_paise,
            cgst: invoice.cgst_paise,
            sgst: invoice.sgst_paise,
            igst: invoice.igst_paise,
            total: invoice.total_paise,
          }}
        />
      </div>
      {invoice.status === "issued" ? (
        <CreditNotes orgId={orgId} invoiceId={invoice.id} canIssue={can(role, "invoice:issue")} outstandingPaise={invoice.outstanding_paise ?? null} />
      ) : null}
      {invoice.notes ? <p className="mt-6 whitespace-pre-line text-sm"><span className="text-muted-foreground">Notes: </span>{invoice.notes}</p> : null}
    </>
  );
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5">{children || "Not set"}</dd>
    </div>
  );
}
