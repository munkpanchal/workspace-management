import { zodResolver } from "@hookform/resolvers/zod";
import { useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Controller, useForm } from "react-hook-form";

import { DateInput } from "@/components/DateInput";
import { FormField } from "@/components/FormField";
import { MoneyInput } from "@/components/MoneyInput";
import { clientsQuery } from "@/features/clients/queries";
import { applyApiError } from "@/lib/form-errors";

import {
  BILLING_TYPES,
  LABELS,
  projectFormSchema,
  STATUSES,
  toProjectBody,
  type ProjectCreateBody,
  type ProjectFormValues,
} from "../schemas";

const FIELDS = ["client_id", "code", "name", "billing_type", "status", "budget_paise", "start_date", "end_date"] as const;

interface Props {
  orgId: string;
  defaultValues: ProjectFormValues;
  /** The code cannot change once a project exists. */
  codeLocked: boolean;
  submitLabel: string;
  onSubmit: (body: ProjectCreateBody) => Promise<unknown>;
  onCancel: () => void;
}

export function ProjectForm({ orgId, defaultValues, codeLocked, submitLabel, onSubmit, onCancel }: Props) {
  // First 100 active clients, by name. A search-as-you-type picker replaces this if orgs outgrow it.
  const { data: clients } = useSuspenseQuery(clientsQuery(orgId, { page: 1, limit: 100, sort: "name", status: "active" }));
  const { register, handleSubmit, setError, control, formState } = useForm<ProjectFormValues>({
    resolver: zodResolver(projectFormSchema),
    defaultValues,
  });
  const { errors, isSubmitting } = formState;
  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(toProjectBody(values));
    } catch (error) {
      applyApiError(error, setError, FIELDS);
    }
  });

  return (
    <form onSubmit={submit} className="max-w-2xl space-y-5" noValidate>
      <FormField id="client_id" label="Client" error={errors.client_id?.message}>
        {(a) => (
          <Controller
            control={control}
            name="client_id"
            render={({ field }) => (
              <Select value={field.value} onValueChange={field.onChange} disabled={codeLocked}>
                <SelectTrigger className="w-full" {...a}>
                  <SelectValue placeholder="Choose a client" />
                </SelectTrigger>
                <SelectContent>
                  {clients.items.map((c) => (
                    <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>
                  ))}
                </SelectContent>
              </Select>
            )}
          />
        )}
      </FormField>
      <div className="grid gap-5 sm:grid-cols-3">
        <FormField id="code" label="Code" hint={codeLocked ? "Fixed after creation." : "Letters, digits, - . _"} error={errors.code?.message}>
          {(a) => <Input className="uppercase" disabled={codeLocked} {...a} {...register("code")} />}
        </FormField>
        <div className="sm:col-span-2">
          <FormField id="name" label="Project name" error={errors.name?.message}>
            {(a) => <Input {...a} {...register("name")} />}
          </FormField>
        </div>
      </div>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField id="billing_type" label="Billing" error={errors.billing_type?.message}>
          {(a) => (
            <Controller
              control={control}
              name="billing_type"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger className="w-full" {...a}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {BILLING_TYPES.map((t) => <SelectItem key={t} value={t}>{LABELS[t]}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="status" label="Status" error={errors.status?.message}>
          {(a) => (
            <Controller
              control={control}
              name="status"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger className="w-full" {...a}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {STATUSES.map((s) => <SelectItem key={s} value={s}>{LABELS[s]}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
      </div>
      <FormField id="budget_paise" label="Budget" hint="Excluding GST." error={errors.budget_paise?.message}>
        {(a) => (
          <Controller
            control={control}
            name="budget_paise"
            render={({ field }) => <MoneyInput value={field.value} onChange={field.onChange} onBlur={field.onBlur} {...a} />}
          />
        )}
      </FormField>
      <div className="grid gap-5 sm:grid-cols-2">
        <FormField id="start_date" label="Start date" error={errors.start_date?.message}>
          {(a) => <DateInput {...a} {...register("start_date")} />}
        </FormField>
        <FormField id="end_date" label="End date" error={errors.end_date?.message}>
          {(a) => <DateInput {...a} {...register("end_date")} />}
        </FormField>
      </div>
      {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={isSubmitting}>{isSubmitting ? "Saving..." : submitLabel}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}
