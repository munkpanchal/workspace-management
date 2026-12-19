import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import { Checkbox } from "@workspace/ui/components/checkbox";
import { Input } from "@workspace/ui/components/input";
import { Label } from "@workspace/ui/components/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Controller, useForm, useWatch } from "react-hook-form";

import { DateInput } from "@/components/DateInput";
import { FormField } from "@/components/FormField";
import { MoneyInput } from "@/components/MoneyInput";
import { clientsQuery } from "@/features/clients/queries";
import { projectsQuery } from "@/features/projects/queries";
import { applyApiError } from "@/lib/form-errors";

import { retainerFormSchema, type RetainerFormValues } from "../schemas";

const NONE = "none";
const FIELDS = [
  "client_id", "project_id", "title", "monthly_amount_paise", "gst_rate", "sac_code", "billing_day", "start_date", "end_date",
] as const;

interface Props {
  orgId: string;
  defaultValues: Partial<RetainerFormValues>;
  clientLocked: boolean;
  /** The start month cannot move once a month has been billed. */
  startLocked: boolean;
  submitLabel: string;
  onSubmit: (values: RetainerFormValues) => Promise<unknown>;
  onCancel: () => void;
}

export function RetainerForm({ orgId, defaultValues, clientLocked, startLocked, submitLabel, onSubmit, onCancel }: Props) {
  const { data: clients } = useSuspenseQuery(clientsQuery(orgId, { page: 1, limit: 100, sort: "name", status: "active" }));
  const { control, register, handleSubmit, setError, formState } = useForm<RetainerFormValues>({
    resolver: zodResolver(retainerFormSchema),
    defaultValues,
  });
  const { errors, isSubmitting } = formState;
  const clientId = useWatch({ control, name: "client_id" });
  const projects = useQuery({
    ...projectsQuery(orgId, { page: 1, limit: 100, sort: "code", client_id: clientId }),
    enabled: clientId !== "",
  });

  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(values);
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
                <Select value={field.value} onValueChange={field.onChange} disabled={clientLocked}>
                  <SelectTrigger className="w-full" {...a}><SelectValue placeholder="Choose a client" /></SelectTrigger>
                  <SelectContent>
                    {clients.items.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="project_id" label="Project (optional)" error={errors.project_id?.message}>
          {(a) => (
            <Controller
              control={control}
              name="project_id"
              render={({ field }) => (
                <Select value={field.value === "" ? NONE : field.value} onValueChange={(v) => { field.onChange(v === NONE ? "" : v); }}>
                  <SelectTrigger className="w-full" {...a}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value={NONE}>No project</SelectItem>
                    {(projects.data?.items ?? []).map((p) => <SelectItem key={p.id} value={p.id}>{p.code} {p.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="title" label="Title (printed on each invoice)" error={errors.title?.message}>
          {(a) => <Input {...a} {...register("title")} />}
        </FormField>
        <FormField id="monthly_amount_paise" label="Monthly amount, before GST" error={errors.monthly_amount_paise?.message}>
          {(a) => (
            <Controller
              control={control}
              name="monthly_amount_paise"
              render={({ field }) => <MoneyInput {...a} value={field.value} onChange={field.onChange} onBlur={field.onBlur} />}
            />
          )}
        </FormField>
        <FormField id="gst_rate" label="GST rate (%)" error={errors.gst_rate?.message}>
          {(a) => <Input inputMode="decimal" {...a} {...register("gst_rate")} />}
        </FormField>
        <FormField id="sac_code" label="SAC code" error={errors.sac_code?.message}>
          {(a) => <Input inputMode="numeric" {...a} {...register("sac_code")} />}
        </FormField>
        <FormField id="billing_day" label="Billing day of the month (1 to 28)" error={errors.billing_day?.message}>
          {(a) => <Input inputMode="numeric" {...a} {...register("billing_day")} />}
        </FormField>
        <FormField
          id="start_date"
          label="Starts"
          error={errors.start_date?.message}
          hint={startLocked ? "Fixed once a month has been billed." : "Any day in the first month to bill."}
        >
          {(a) => <DateInput {...a} disabled={startLocked} {...register("start_date")} />}
        </FormField>
        <FormField id="end_date" label="Ends (optional)" error={errors.end_date?.message}>
          {(a) => <DateInput {...a} {...register("end_date")} />}
        </FormField>
      </div>
      <div className="flex items-start gap-2">
        <Controller
          control={control}
          name="auto_issue"
          render={({ field }) => (
            <Checkbox id="auto_issue" checked={field.value} onCheckedChange={(v) => { field.onChange(v === true); }} />
          )}
        />
        <Label htmlFor="auto_issue" className="font-normal">
          Issue each invoice automatically. Leave this off to review every draft first.
        </Label>
      </div>
      {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={isSubmitting}>{isSubmitting ? "Saving..." : submitLabel}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
