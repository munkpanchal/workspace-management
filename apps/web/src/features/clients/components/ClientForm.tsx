import { zodResolver } from "@hookform/resolvers/zod";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { Textarea } from "@workspace/ui/components/textarea";
import { useForm } from "react-hook-form";

import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { clientFormSchema, type ClientBody, type ClientFormValues } from "../schemas";
import { toClientBody } from "../schemas";

const FIELDS = ["name", "legal_name", "gstin", "pan", "state_code", "billing_address", "email", "payment_terms_days", "default_tds_section", "default_tds_rate"] as const;
// API field names that differ from form field names.
const RENAMED = { default_tds_rate_bps: "default_tds_rate" } as const;

interface Props {
  defaultValues: ClientFormValues;
  submitLabel: string;
  onSubmit: (body: ClientBody) => Promise<unknown>;
  onCancel: () => void;
}

export function ClientForm({ defaultValues, submitLabel, onSubmit, onCancel }: Props) {
  const { register, handleSubmit, setError, formState } = useForm<ClientFormValues>({
    resolver: zodResolver(clientFormSchema),
    defaultValues,
  });
  const { errors, isSubmitting } = formState;

  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(toClientBody(values));
    } catch (error) {
      applyApiError(error, setError, FIELDS, {}, RENAMED);
    }
  });

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-5" noValidate>
      <FormField id="name" label="Client name" error={errors.name?.message}>
        {(a) => <Input {...a} {...register("name")} />}
      </FormField>
      <FormField id="legal_name" label="Legal name" hint="As it appears on invoices, if different." error={errors.legal_name?.message}>
        {(a) => <Input {...a} {...register("legal_name")} />}
      </FormField>
      <div className="grid gap-5 sm:grid-cols-3">
        <FormField id="gstin" label="GSTIN" hint="Leave empty for unregistered clients." error={errors.gstin?.message}>
          {(a) => <Input maxLength={15} className="uppercase" {...a} {...register("gstin")} />}
        </FormField>
        <FormField id="pan" label="PAN" error={errors.pan?.message}>
          {(a) => <Input maxLength={10} className="uppercase" {...a} {...register("pan")} />}
        </FormField>
        <FormField id="state_code" label="State code" hint="Filled from the GSTIN when empty." error={errors.state_code?.message}>
          {(a) => <Input inputMode="numeric" maxLength={2} {...a} {...register("state_code")} />}
        </FormField>
      </div>
      <FormField id="billing_address" label="Billing address" error={errors.billing_address?.message}>
        {(a) => <Textarea rows={3} {...a} {...register("billing_address")} />}
      </FormField>
      <FormField id="email" label="Billing email" error={errors.email?.message}>
        {(a) => <Input type="email" {...a} {...register("email")} />}
      </FormField>
      <div className="grid gap-5 sm:grid-cols-3">
        <FormField id="payment_terms_days" label="Payment terms (days)" hint="Empty uses the organization default." error={errors.payment_terms_days?.message}>
          {(a) => <Input inputMode="numeric" {...a} {...register("payment_terms_days")} />}
        </FormField>
        <FormField id="default_tds_section" label="TDS section" hint="A label only, for example 194J." error={errors.default_tds_section?.message}>
          {(a) => <Input {...a} {...register("default_tds_section")} />}
        </FormField>
        <FormField id="default_tds_rate" label="TDS rate (%)" hint="Suggested when recording a payment." error={errors.default_tds_rate?.message}>
          {(a) => <Input inputMode="decimal" {...a} {...register("default_tds_rate")} />}
        </FormField>
      </div>
      {errors.root ? (
        <p role="alert" className="text-sm text-destructive">{errors.root.message}</p>
      ) : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={isSubmitting}>{isSubmitting ? "Saving..." : submitLabel}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
