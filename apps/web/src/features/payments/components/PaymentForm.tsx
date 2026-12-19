import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { Textarea } from "@workspace/ui/components/textarea";
import { useState } from "react";
import { Controller, useForm, useWatch } from "react-hook-form";
import { toast } from "sonner";

import { DateInput } from "@/components/DateInput";
import { FormField } from "@/components/FormField";
import { Money } from "@/components/Money";
import { MoneyInput } from "@/components/MoneyInput";
import { clientQuery, clientsQuery } from "@/features/clients/queries";
import { applyApiError } from "@/lib/form-errors";
import { suggestedTds } from "@/lib/gst";

import { useCreatePayment } from "../mutations";
import { openInvoicesQuery } from "../queries";
import {
  checkAllocations,
  METHOD_LABELS,
  METHODS,
  paymentFormSchema,
  toAllocations,
  type AllocationDraft,
  type PaymentFormValues,
} from "../schemas";

const FIELDS = ["client_id", "received_on", "method", "reference", "amount_paise", "notes"] as const;

export function PaymentForm({
  orgId,
  initialClientId,
  onCreated,
}: {
  orgId: string;
  initialClientId: string | undefined;
  onCreated: (paymentId: string) => void;
}) {
  const { data: clients } = useSuspenseQuery(clientsQuery(orgId, { page: 1, limit: 100, sort: "name", status: "active" }));
  const create = useCreatePayment(orgId);
  // One key per intent: a retry after a lost response replays instead of recording twice.
  const [key, setKey] = useState(() => crypto.randomUUID());
  const [drafts, setDrafts] = useState<Record<string, AllocationDraft>>({});
  const [allocError, setAllocError] = useState<string | null>(null);
  // MoneyInput keeps its own text, so it is remounted (new key) only when Settle fills it in.
  const [filled, setFilled] = useState<Record<string, number>>({});

  const { control, register, handleSubmit, setError, formState } = useForm<PaymentFormValues>({
    resolver: zodResolver(paymentFormSchema),
    defaultValues: {
      client_id: initialClientId ?? "",
      received_on: new Date().toLocaleDateString("en-CA"),
      method: "bank_transfer",
      reference: "",
      notes: "",
    },
  });
  const clientId = useWatch({ control, name: "client_id" });
  // Empty until the user types a valid amount, which the form types cannot express.
  const amount = useWatch({ control, name: "amount_paise" }) as number | undefined;
  const { errors } = formState;

  const openInvoices = useQuery({ ...openInvoicesQuery(orgId, clientId), enabled: clientId !== "" });
  const client = useQuery({ ...clientQuery(orgId, clientId), enabled: clientId !== "" });
  const open = (openInvoices.data?.items ?? []).filter((i) => (i.outstanding_paise ?? 0) > 0);
  const tdsRate = client.data?.default_tds_rate_bps ?? 0;
  const cashApplied = toAllocations(drafts).reduce((s, a) => s + a.cash_paise, 0);
  const unapplied = amount === undefined ? undefined : amount - cashApplied;

  const setDraft = (id: string, patch: Partial<AllocationDraft>) => {
    setDrafts((d) => ({ ...d, [id]: { cash: undefined, tds: undefined, ...d[id], ...patch } }));
  };

  const settle = (id: string, taxable: number, outstanding: number) => {
    const tds = Math.min(suggestedTds(taxable, tdsRate), outstanding);
    const room = Math.max(0, (amount ?? 0) - (cashApplied - (drafts[id]?.cash ?? 0)));
    setDraft(id, { tds: tds > 0 ? tds : undefined, cash: Math.min(outstanding - tds, room) || undefined });
    setFilled((f) => ({ ...f, [id]: (f[id] ?? 0) + 1 }));
  };

  const submit = handleSubmit(async (v) => {
    const problem = checkAllocations(v.amount_paise, open, drafts);
    setAllocError(problem);
    if (problem) return;
    try {
      const payment = await create.mutateAsync({
        key,
        body: {
          client_id: v.client_id,
          received_on: v.received_on,
          method: v.method,
          reference: v.reference === "" ? null : v.reference,
          amount_paise: v.amount_paise,
          notes: v.notes === "" ? null : v.notes,
          allocations: toAllocations(drafts),
        },
      });
      setKey(crypto.randomUUID());
      toast.success("Payment recorded");
      onCreated(payment.id);
    } catch (error) {
      applyApiError(error, setError, FIELDS);
    }
  });

  return (
    <form onSubmit={submit} noValidate className="max-w-3xl space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <FormField id="client_id" label="Client" error={errors.client_id?.message}>
          {(a) => (
            <Controller
              control={control}
              name="client_id"
              render={({ field }) => (
                <Select value={field.value} onValueChange={(v) => { field.onChange(v); setDrafts({}); setFilled({}); }}>
                  <SelectTrigger className="w-full" {...a}><SelectValue placeholder="Choose a client" /></SelectTrigger>
                  <SelectContent>
                    {clients.items.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="amount_paise" label="Amount received" error={errors.amount_paise?.message}>
          {(a) => (
            <Controller
              control={control}
              name="amount_paise"
              render={({ field }) => <MoneyInput {...a} value={field.value} onChange={field.onChange} onBlur={field.onBlur} />}
            />
          )}
        </FormField>
        <FormField id="received_on" label="Received on" error={errors.received_on?.message}>
          {(a) => <DateInput {...a} {...register("received_on")} />}
        </FormField>
        <FormField id="method" label="Method" error={errors.method?.message}>
          {(a) => (
            <Controller
              control={control}
              name="method"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger className="w-full" {...a}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {METHODS.map((m) => <SelectItem key={m} value={m}>{METHOD_LABELS[m]}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="reference" label="Reference (UTR, cheque number)" error={errors.reference?.message}>
          {(a) => <Input {...a} {...register("reference")} />}
        </FormField>
        <FormField id="notes" label="Notes" error={errors.notes?.message}>
          {(a) => <Textarea rows={1} {...a} {...register("notes")} />}
        </FormField>
      </div>

      {clientId !== "" ? (
        <section aria-labelledby="apply-heading" className="space-y-2">
          <h2 id="apply-heading" className="text-lg font-semibold">Apply to invoices</h2>
          <p className="text-sm text-muted-foreground">
            TDS settles part of an invoice without any cash arriving. It is suggested from the taxable value at the
            client&apos;s default rate ({tdsRate / 100}%); change it to match the certificate.
            Cash you leave unapplied stays as credit for this client.
          </p>
          {open.length === 0 ? (
            <p className="text-sm text-muted-foreground">{openInvoices.isPending ? "Loading invoices..." : "This client has no unpaid invoices."}</p>
          ) : (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Invoice</TableHead>
                  <TableHead className="text-right">Outstanding</TableHead>
                  <TableHead className="w-40">Cash</TableHead>
                  <TableHead className="w-40">TDS</TableHead>
                  <TableHead><span className="sr-only">Actions</span></TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {open.map((inv) => {
                  const d = drafts[inv.id];
                  return (
                    <TableRow key={`${inv.id}-${String(filled[inv.id] ?? 0)}`}>
                      <TableCell>{inv.number}</TableCell>
                      <TableCell className="text-right"><Money paise={inv.outstanding_paise ?? 0} /></TableCell>
                      <TableCell>
                        <MoneyInput id={`cash-${inv.id}`} aria-label={`Cash for ${inv.number ?? "invoice"}`} value={d?.cash} onChange={(cash) => { setDraft(inv.id, { cash }); }} />
                      </TableCell>
                      <TableCell>
                        <MoneyInput id={`tds-${inv.id}`} aria-label={`TDS for ${inv.number ?? "invoice"}`} value={d?.tds} onChange={(tds) => { setDraft(inv.id, { tds }); }} />
                      </TableCell>
                      <TableCell>
                        <Button type="button" variant="outline" size="sm" onClick={() => { settle(inv.id, inv.subtotal_paise, inv.outstanding_paise ?? 0); }}>
                          Settle
                        </Button>
                      </TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
          {unapplied !== undefined ? (
            <p className="text-sm" aria-live="polite">
              Left unapplied: <Money paise={unapplied} className={unapplied < 0 ? "text-destructive" : ""} />
            </p>
          ) : null}
          {allocError ? <p role="alert" className="text-sm text-destructive">{allocError}</p> : null}
        </section>
      ) : null}

      {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      <Button type="submit" disabled={create.isPending}>{create.isPending ? "Recording..." : "Record payment"}</Button>
    </form>
  );
}
