import { zodResolver } from "@hookform/resolvers/zod";
import { useQuery, useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import { Checkbox } from "@workspace/ui/components/checkbox";
import { Input } from "@workspace/ui/components/input";
import { Label } from "@workspace/ui/components/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Textarea } from "@workspace/ui/components/textarea";
import { Controller, useFieldArray, useForm, useWatch, type Path } from "react-hook-form";

import { DateInput } from "@/components/DateInput";
import { FormField } from "@/components/FormField";
import { Money } from "@/components/Money";
import { MoneyInput } from "@/components/MoneyInput";
import { clientsQuery } from "@/features/clients/queries";
import { projectsQuery } from "@/features/projects/queries";
import { lineTax, sumTotals } from "@/lib/gst";
import { applyApiError } from "@/lib/form-errors";
import { parsePercentToBps } from "@/lib/money";

import {
  invoiceFormSchema,
  newLine,
  type InvoiceFormValues,
} from "../schemas";
import { TotalsSummary } from "./TotalsSummary";

const NONE = "none";
const FIELDS = ["client_id", "place_of_supply_state_code", "issue_date", "due_date", "notes"] as const;

interface Props {
  orgId: string;
  /** The organization's own state code, which decides CGST/SGST versus IGST. Null if not set. */
  orgState: string | null;
  defaults: { rateBps: number; sac: string | null };
  defaultValues: InvoiceFormValues;
  /** The client cannot change once the invoice exists. */
  clientLocked: boolean;
  submitLabel: string;
  onSubmit: (values: InvoiceFormValues) => Promise<unknown>;
  onCancel: () => void;
}

export function InvoiceEditor({ orgId, orgState, defaults, defaultValues, clientLocked, submitLabel, onSubmit, onCancel }: Props) {
  const { data: clients } = useSuspenseQuery(clientsQuery(orgId, { page: 1, limit: 100, sort: "name", status: "active" }));
  const form = useForm<InvoiceFormValues>({ resolver: zodResolver(invoiceFormSchema), defaultValues });
  const { register, control, handleSubmit, setError, setValue, formState } = form;
  const { errors, isSubmitting } = formState;
  const { fields, append, remove } = useFieldArray({ control, name: "lines" });

  const clientId = useWatch({ control, name: "client_id" });
  const place = useWatch({ control, name: "place_of_supply_state_code" });
  const lines = useWatch({ control, name: "lines" });
  const projects = useQuery({
    ...projectsQuery(orgId, { page: 1, limit: 100, sort: "code", client_id: clientId }),
    enabled: clientId !== "",
  });

  const mode = orgState === null ? null : orgState === place ? "intra" : "inter";
  const computed = lines.map((l) =>
    mode === null
      ? null
      : lineTax({ quantity: l.quantity, unitPricePaise: l.unit_price_paise, rateBps: parsePercentToBps(l.gst_rate) ?? undefined }, mode === "intra"),
  );
  const totals = sumTotals(computed);

  const submit = handleSubmit(async (values) => {
    try {
      await onSubmit(values);
    } catch (error) {
      // Line errors arrive as lines.N.field; only the rate is named differently in the form.
      applyApiError(error, setError, [...FIELDS, ...lineFieldPaths(values.lines.length)], {}, lineAliases(values.lines.length));
    }
  });

  return (
    <form onSubmit={submit} className="space-y-8" noValidate>
      <div className="grid max-w-3xl gap-5 sm:grid-cols-2">
        <FormField id="client_id" label="Client" error={errors.client_id?.message}>
          {(a) => (
            <Controller
              control={control}
              name="client_id"
              render={({ field }) => (
                <Select
                  value={field.value}
                  disabled={clientLocked}
                  onValueChange={(id) => {
                    field.onChange(id);
                    const state = clients.items.find((c) => c.id === id)?.state_code;
                    if (state) setValue("place_of_supply_state_code", state, { shouldValidate: true });
                    form.getValues("lines").forEach((_, i) => { setValue(`lines.${i}.project_id`, ""); });
                  }}
                >
                  <SelectTrigger className="w-full" {...a}><SelectValue placeholder="Choose a client" /></SelectTrigger>
                  <SelectContent>
                    {clients.items.map((c) => <SelectItem key={c.id} value={c.id}>{c.name}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="place_of_supply_state_code" label="Place of supply (state code)" hint="Decides CGST/SGST versus IGST." error={errors.place_of_supply_state_code?.message}>
          {(a) => <Input inputMode="numeric" maxLength={2} {...a} {...register("place_of_supply_state_code")} />}
        </FormField>
        <FormField id="issue_date" label="Issue date" hint="Empty means today when issued." error={errors.issue_date?.message}>
          {(a) => <DateInput {...a} {...register("issue_date")} />}
        </FormField>
        <FormField id="due_date" label="Due date" hint="Empty uses the client's payment terms." error={errors.due_date?.message}>
          {(a) => <DateInput {...a} {...register("due_date")} />}
        </FormField>
        <div className="flex items-center gap-2 sm:col-span-2">
          <Controller
            control={control}
            name="reverse_charge"
            render={({ field }) => (
              <Checkbox id="reverse_charge" checked={field.value} onCheckedChange={(v) => { field.onChange(v === true); }} />
            )}
          />
          <Label htmlFor="reverse_charge">Tax is payable on reverse charge</Label>
        </div>
      </div>

      <section aria-labelledby="lines-heading" className="space-y-3">
        <h2 id="lines-heading" className="text-sm font-semibold">Lines</h2>
        {fields.length === 0 ? <p className="text-sm text-muted-foreground">No lines yet. An invoice needs at least one before it can be issued.</p> : null}
        {fields.map((f, i) => {
          const line = errors.lines?.[i];
          const tax = computed[i];
          return (
            <fieldset key={f.id} className="space-y-3 rounded-md border p-4">
              <legend className="px-1 text-xs text-muted-foreground">Line {i + 1}</legend>
              <div className="grid gap-4 sm:grid-cols-6">
                <div className="sm:col-span-4">
                  <FormField id={`line-${String(i)}-description`} label="Description" error={line?.description?.message}>
                    {(a) => <Input {...a} {...register(`lines.${i}.description`)} />}
                  </FormField>
                </div>
                <div className="sm:col-span-2">
                  <FormField id={`line-${String(i)}-project`} label="Project" error={line?.project_id?.message}>
                    {(a) => (
                      <Controller
                        control={control}
                        name={`lines.${i}.project_id`}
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
                </div>
                <FormField id={`line-${String(i)}-sac`} label="SAC" error={line?.sac_code?.message}>
                  {(a) => <Input inputMode="numeric" {...a} {...register(`lines.${i}.sac_code`)} />}
                </FormField>
                <FormField id={`line-${String(i)}-qty`} label="Quantity" error={line?.quantity?.message}>
                  {(a) => <Input inputMode="decimal" {...a} {...register(`lines.${i}.quantity`)} />}
                </FormField>
                <div className="sm:col-span-2">
                  <FormField id={`line-${String(i)}-price`} label="Unit price" hint="Excluding GST." error={line?.unit_price_paise?.message}>
                    {(a) => (
                      <Controller
                        control={control}
                        name={`lines.${i}.unit_price_paise`}
                        render={({ field }) => <MoneyInput key={f.id} value={field.value} onChange={field.onChange} onBlur={field.onBlur} {...a} />}
                      />
                    )}
                  </FormField>
                </div>
                <FormField id={`line-${String(i)}-rate`} label="GST rate (%)" error={line?.gst_rate?.message}>
                  {(a) => <Input inputMode="decimal" {...a} {...register(`lines.${i}.gst_rate`)} />}
                </FormField>
              </div>
              <div className="flex items-center justify-between text-sm">
                <span className="text-muted-foreground">
                  Taxable value: {tax ? <Money paise={tax.taxable} /> : "enter quantity, price and rate"}
                </span>
                <Button type="button" variant="ghost" size="sm" onClick={() => { remove(i); }}>Remove line</Button>
              </div>
            </fieldset>
          );
        })}
        <Button type="button" variant="outline" onClick={() => { append(newLine(defaults)); }}>Add line</Button>
        {errors.lines?.root ? <p role="alert" className="text-sm text-destructive">{errors.lines.root.message}</p> : null}
      </section>

      <TotalsSummary totals={totals} mode={mode} />
      <p className="text-right text-xs text-muted-foreground">A preview. The server recalculates the exact amounts when you save.</p>

      <FormField id="notes" label="Notes" hint="Printed on the invoice." error={errors.notes?.message}>
        {(a) => <Textarea rows={3} className="max-w-3xl" {...a} {...register("notes")} />}
      </FormField>
      {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      <div className="flex gap-2">
        <Button type="submit" disabled={isSubmitting}>{isSubmitting ? "Saving..." : submitLabel}</Button>
        <Button type="button" variant="outline" onClick={onCancel}>Cancel</Button>
      </div>
    </form>
  );
}

const LINE_KEYS = ["description", "project_id", "sac_code", "quantity", "unit_price_paise", "gst_rate"] as const;

function lineFieldPaths(count: number): Path<InvoiceFormValues>[] {
  return Array.from({ length: count }, (_, i) => LINE_KEYS.map((k): Path<InvoiceFormValues> => `lines.${i}.${k}`)).flat();
}

function lineAliases(count: number): Record<string, Path<InvoiceFormValues>> {
  return Object.fromEntries(
    Array.from({ length: count }, (_, i) => [`lines.${i}.gst_rate_bps`, `lines.${i}.gst_rate`] as const),
  );
}
