import { zodResolver } from "@hookform/resolvers/zod";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@workspace/ui/components/dialog";
import { Input } from "@workspace/ui/components/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { Textarea } from "@workspace/ui/components/textarea";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";
import { toast } from "sonner";

import { FormField } from "@/components/FormField";
import { Money } from "@/components/Money";
import { MoneyInput } from "@/components/MoneyInput";
import { creditNotesQuery } from "@/features/invoices/queries";
import { applyApiError } from "@/lib/form-errors";
import { parsePercentToBps } from "@/lib/money";

import { useCreateCreditNote } from "../mutations";
import { creditNoteFormSchema, type CreditNoteFormValues } from "../schemas";

export function CreditNotes({ orgId, invoiceId, canIssue, outstandingPaise }: { orgId: string; invoiceId: string; canIssue: boolean; outstandingPaise: number | null }) {
  const { data: notes } = useSuspenseQuery(creditNotesQuery(orgId, invoiceId));
  return (
    <section aria-labelledby="credit-notes" className="mt-8 space-y-3">
      <div className="flex items-center justify-between">
        <h2 id="credit-notes" className="text-lg font-semibold">Credit notes</h2>
        {canIssue ? <CreditNoteDialog orgId={orgId} invoiceId={invoiceId} outstandingPaise={outstandingPaise} /> : null}
      </div>
      {notes.length === 0 ? (
        <p className="text-sm text-muted-foreground">None. Raise one to reduce what this invoice charges after it was issued.</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Number</TableHead>
              <TableHead>Date</TableHead>
              <TableHead>Reason</TableHead>
              <TableHead className="text-right">Taxable</TableHead>
              <TableHead className="text-right">Total</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {notes.map((n) => (
              <TableRow key={n.id}>
                <TableCell>{n.number}</TableCell>
                <TableCell>{n.issue_date}</TableCell>
                <TableCell>{n.reason}</TableCell>
                <TableCell className="text-right"><Money paise={n.taxable_paise} /></TableCell>
                <TableCell className="text-right"><Money paise={n.total_paise} /></TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </section>
  );
}

function CreditNoteDialog({ orgId, invoiceId, outstandingPaise }: { orgId: string; invoiceId: string; outstandingPaise: number | null }) {
  const [open, setOpen] = useState(false);
  const create = useCreateCreditNote(orgId, invoiceId);
  const { control, register, handleSubmit, setError, reset, formState } = useForm<CreditNoteFormValues>({
    resolver: zodResolver(creditNoteFormSchema),
    defaultValues: { gst_rate: "18", reason: "" },
  });
  const { errors } = formState;
  const submit = handleSubmit(async (v) => {
    try {
      await create.mutateAsync({ taxable_paise: v.taxable_paise, gst_rate_bps: parsePercentToBps(v.gst_rate) ?? 0, reason: v.reason });
      toast.success("Credit note issued");
      setOpen(false);
      reset();
    } catch (error) {
      applyApiError(error, setError, ["taxable_paise", "gst_rate", "reason"], {}, { gst_rate_bps: "gst_rate" });
    }
  });
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="outline">Raise credit note</Button></DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} noValidate className="space-y-4">
          <DialogHeader>
            <DialogTitle>Raise a credit note</DialogTitle>
            <DialogDescription>
              It gets its own number and cannot be edited or removed. GST follows this invoice (CGST and SGST, or IGST).
              {outstandingPaise === null ? "" : " The credit cannot be more than what is still outstanding."}
            </DialogDescription>
          </DialogHeader>
          {outstandingPaise === null ? null : <p className="text-sm">Outstanding: <Money paise={outstandingPaise} /></p>}
          <FormField id="cn-taxable" label="Amount before GST" error={errors.taxable_paise?.message}>
            {(a) => (
              <Controller control={control} name="taxable_paise" render={({ field }) => <MoneyInput {...a} value={field.value} onChange={field.onChange} onBlur={field.onBlur} />} />
            )}
          </FormField>
          <FormField id="cn-rate" label="GST rate (%)" error={errors.gst_rate?.message}>
            {(a) => <Input inputMode="decimal" {...a} {...register("gst_rate")} />}
          </FormField>
          <FormField id="cn-reason" label="Reason" error={errors.reason?.message}>
            {(a) => <Textarea rows={3} {...a} {...register("reason")} />}
          </FormField>
          {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => { setOpen(false); }}>Cancel</Button>
            <Button type="submit" disabled={create.isPending}>{create.isPending ? "Issuing..." : "Issue credit note"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
