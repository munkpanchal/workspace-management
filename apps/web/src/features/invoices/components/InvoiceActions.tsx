import { zodResolver } from "@hookform/resolvers/zod";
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
import { Textarea } from "@workspace/ui/components/textarea";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { toast } from "sonner";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useSendInvoice, useVoidInvoice } from "../mutations";
import { sendSchema, voidSchema, type SendFormValues, type VoidFormValues } from "../schemas";

export function VoidDialog({ orgId, invoiceId, number }: { orgId: string; invoiceId: string; number: string }) {
  const [open, setOpen] = useState(false);
  const voidInvoice = useVoidInvoice(orgId, invoiceId);
  const { register, handleSubmit, setError, reset, formState } = useForm<VoidFormValues>({
    resolver: zodResolver(voidSchema),
    defaultValues: { reason: "" },
  });
  const submit = handleSubmit(async ({ reason }) => {
    try {
      await voidInvoice.mutateAsync(reason);
      setOpen(false);
      reset();
    } catch (error) {
      applyApiError(error, setError, ["reason"]);
    }
  });
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="destructive">Void</Button></DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} noValidate className="space-y-4">
          <DialogHeader>
            <DialogTitle>Void {number}?</DialogTitle>
            <DialogDescription>
              The invoice stays on record with its number and cannot be reopened. Use a credit note to correct
              an invoice that was already paid or partly paid.
            </DialogDescription>
          </DialogHeader>
          <FormField id="void-reason" label="Reason" error={formState.errors.reason?.message}>
            {(a) => <Textarea rows={3} {...a} {...register("reason")} />}
          </FormField>
          {formState.errors.root ? <p role="alert" className="text-sm text-destructive">{formState.errors.root.message}</p> : null}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => { setOpen(false); }}>Cancel</Button>
            <Button type="submit" variant="destructive" disabled={voidInvoice.isPending}>
              {voidInvoice.isPending ? "Voiding..." : "Void invoice"}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}

export function SendDialog({ orgId, invoiceId, number, defaultTo }: { orgId: string; invoiceId: string; number: string; defaultTo: string }) {
  const [open, setOpen] = useState(false);
  const send = useSendInvoice(orgId, invoiceId);
  const { register, handleSubmit, setError, formState } = useForm<SendFormValues>({
    resolver: zodResolver(sendSchema),
    defaultValues: { to: defaultTo, message: "" },
  });
  const submit = handleSubmit(async (v) => {
    try {
      await send.mutateAsync({
        to: v.to.split(",").map((s) => s.trim()).filter(Boolean),
        message: v.message === "" ? null : v.message,
      });
      toast.success("Invoice queued for sending");
      setOpen(false);
    } catch (error) {
      applyApiError(error, setError, ["to", "message"]);
    }
  });
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button variant="outline">Send</Button></DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} noValidate className="space-y-4">
          <DialogHeader>
            <DialogTitle>Email {number}</DialogTitle>
            <DialogDescription>The PDF is attached. Sending the same invoice twice emails it twice.</DialogDescription>
          </DialogHeader>
          <FormField id="send-to" label="To" hint="Up to 5 addresses, separated by commas." error={formState.errors.to?.message}>
            {(a) => <Input {...a} {...register("to")} />}
          </FormField>
          <FormField id="send-message" label="Message" hint="Optional." error={formState.errors.message?.message}>
            {(a) => <Textarea rows={3} {...a} {...register("message")} />}
          </FormField>
          {formState.errors.root ? <p role="alert" className="text-sm text-destructive">{formState.errors.root.message}</p> : null}
          <DialogFooter>
            <Button type="button" variant="outline" onClick={() => { setOpen(false); }}>Cancel</Button>
            <Button type="submit" disabled={send.isPending}>{send.isPending ? "Sending..." : "Send invoice"}</Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
