import { useQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { useState } from "react";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { FormField } from "@/components/FormField";
import { Money } from "@/components/Money";
import { MoneyInput } from "@/components/MoneyInput";
import { PageHeader } from "@/components/PageHeader";
import { clientQuery } from "@/features/clients/queries";
import { ApiError } from "@workspace/api-client";
import { suggestedTds } from "@/lib/gst";

import { useAddAllocation, useDeleteAllocation, useDeletePayment } from "../mutations";
import { openInvoicesQuery } from "../queries";
import { METHOD_LABELS } from "../schemas";

type Payment = components["schemas"]["PaymentOut"];

export function PaymentDetail({ orgId, payment, onDeleted }: { orgId: string; payment: Payment; onDeleted: () => void }) {
  const remove = useDeletePayment(orgId, payment.id);
  const removeAllocation = useDeleteAllocation(orgId, payment.id);
  return (
    <>
      <PageHeader
        title={`Payment of ${payment.received_on}`}
        description={payment.client_name}
        actions={
          <ConfirmDialog
            trigger={<Button variant="outline">Delete payment</Button>}
            title="Delete this payment?"
            description="The payment and everything applied from it are removed, and those invoices owe the money again. The deletion is written to the audit log."
            confirmLabel="Delete payment"
            onConfirm={() => { remove.mutate(undefined, { onSuccess: onDeleted }); }}
          />
        }
      />
      <dl className="mb-6 grid max-w-3xl gap-x-8 gap-y-3 text-sm sm:grid-cols-4">
        <Item label="Amount"><Money paise={payment.amount_paise} /></Item>
        <Item label="Applied (cash)"><Money paise={payment.allocated_paise} /></Item>
        <Item label="Unapplied"><Money paise={payment.unapplied_paise} /></Item>
        <Item label="Method">{METHOD_LABELS[payment.method]}</Item>
        <Item label="Reference">{payment.reference}</Item>
        <Item label="Notes">{payment.notes}</Item>
      </dl>
      <h2 className="mb-2 text-lg font-semibold">Applied to</h2>
      {payment.allocations.length === 0 ? (
        <p className="mb-4 text-sm text-muted-foreground">Nothing applied yet. The full amount is credit for this client.</p>
      ) : (
        <Table className="mb-4">
          <TableHeader>
            <TableRow>
              <TableHead>Invoice</TableHead>
              <TableHead className="text-right">Cash</TableHead>
              <TableHead className="text-right">TDS</TableHead>
              <TableHead><span className="sr-only">Actions</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {payment.allocations.map((a) => (
              <TableRow key={a.id}>
                <TableCell>
                  <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: a.invoice_id }} className="text-primary underline-offset-4 hover:underline">
                    {a.invoice_number}
                  </Link>
                </TableCell>
                <TableCell className="text-right"><Money paise={a.cash_paise} /></TableCell>
                <TableCell className="text-right"><Money paise={a.tds_paise} /></TableCell>
                <TableCell className="text-right">
                  <ConfirmDialog
                    trigger={<Button variant="outline" size="sm">Remove</Button>}
                    title={`Remove the allocation to ${a.invoice_number ?? "this invoice"}?`}
                    description="The invoice owes this amount again. The removal is written to the audit log."
                    confirmLabel="Remove"
                    onConfirm={() => { removeAllocation.mutate(a.id); }}
                  />
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <AddAllocation orgId={orgId} payment={payment} />
    </>
  );
}

function AddAllocation({ orgId, payment }: { orgId: string; payment: Payment }) {
  const add = useAddAllocation(orgId, payment.id);
  const invoices = useQuery(openInvoicesQuery(orgId, payment.client_id));
  const client = useQuery(clientQuery(orgId, payment.client_id));
  const taken = new Set(payment.allocations.map((a) => a.invoice_id));
  const open = (invoices.data?.items ?? []).filter((i) => (i.outstanding_paise ?? 0) > 0 && !taken.has(i.id));
  const [invoiceId, setInvoiceId] = useState("");
  const [cash, setCash] = useState<number | undefined>();
  const [tds, setTds] = useState<number | undefined>();
  const [error, setError] = useState<string | null>(null);
  // Remounts the money inputs after a suggestion or a successful add.
  const [version, setVersion] = useState(0);
  const chosen = open.find((i) => i.id === invoiceId);

  if (open.length === 0) return null;

  const suggest = () => {
    if (!chosen) return;
    const t = Math.min(suggestedTds(chosen.subtotal_paise, client.data?.default_tds_rate_bps ?? 0), chosen.outstanding_paise ?? 0);
    setTds(t > 0 ? t : undefined);
    setCash(Math.min((chosen.outstanding_paise ?? 0) - t, payment.unapplied_paise) || undefined);
    setVersion((v) => v + 1);
  };

  const submit = async () => {
    setError(null);
    try {
      await add.mutateAsync({ invoice_id: invoiceId, cash_paise: cash ?? 0, tds_paise: tds ?? 0 });
      toast.success("Applied");
      setInvoiceId("");
      setCash(undefined);
      setTds(undefined);
      setVersion((v) => v + 1);
    } catch (e) {
      setError(e instanceof ApiError ? e.message : "Could not apply the payment");
    }
  };

  return (
    <section aria-labelledby="add-alloc" className="max-w-3xl space-y-3">
      <h2 id="add-alloc" className="text-lg font-semibold">Apply to another invoice</h2>
      <div className="grid gap-3 sm:grid-cols-3">
        <FormField id="alloc-invoice" label="Invoice">
          {(a) => (
            <Select value={invoiceId} onValueChange={setInvoiceId}>
              <SelectTrigger className="w-full" {...a}><SelectValue placeholder="Choose an invoice" /></SelectTrigger>
              <SelectContent>
                {open.map((i) => <SelectItem key={i.id} value={i.id}>{i.number}</SelectItem>)}
              </SelectContent>
            </Select>
          )}
        </FormField>
        <FormField id="alloc-cash" label="Cash">
          {(a) => <MoneyInput key={`c${String(version)}`} {...a} value={cash} onChange={setCash} />}
        </FormField>
        <FormField id="alloc-tds" label="TDS">
          {(a) => <MoneyInput key={`t${String(version)}`} {...a} value={tds} onChange={setTds} />}
        </FormField>
      </div>
      {chosen ? <p className="text-sm text-muted-foreground">Outstanding on {chosen.number}: <Money paise={chosen.outstanding_paise ?? 0} /></p> : null}
      {error ? <p role="alert" className="text-sm text-destructive">{error}</p> : null}
      <div className="flex gap-2">
        <Button type="button" variant="outline" disabled={!chosen} onClick={suggest}>Suggest TDS and cash</Button>
        <Button type="button" disabled={!chosen || add.isPending || (cash ?? 0) + (tds ?? 0) === 0} onClick={() => { void submit(); }}>
          {add.isPending ? "Applying..." : "Apply"}
        </Button>
      </div>
    </section>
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
