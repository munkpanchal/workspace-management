import { zodResolver } from "@hookform/resolvers/zod";
import { useSuspenseQuery } from "@tanstack/react-query";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Input } from "@workspace/ui/components/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@workspace/ui/components/select";
import { Sheet, SheetContent, SheetDescription, SheetFooter, SheetHeader, SheetTitle } from "@workspace/ui/components/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { DateInput } from "@/components/DateInput";
import { EmptyState } from "@/components/EmptyState";
import { FormField } from "@/components/FormField";
import { Money } from "@/components/Money";
import { MoneyInput } from "@/components/MoneyInput";
import { applyApiError } from "@/lib/form-errors";

import { useDeleteCost, useSaveCost } from "../mutations";
import { costsQuery } from "../queries";
import { COST_CATEGORIES, costFormSchema, costToForm, LABELS, type CostFormValues } from "../schemas";

type Cost = components["schemas"]["CostOut"];
const PAGE_SIZE = 25;

export function CostsPanel({ orgId, projectId, canWrite }: { orgId: string; projectId: string; canWrite: boolean }) {
  const [page, setPage] = useState(1);
  const { data } = useSuspenseQuery(costsQuery(orgId, projectId, { page, limit: PAGE_SIZE }));
  const remove = useDeleteCost(orgId, projectId);
  const [editing, setEditing] = useState<Cost | null | undefined>(undefined);
  const lastPage = Math.max(1, Math.ceil(data.total / PAGE_SIZE));

  return (
    <div className="space-y-4">
      {canWrite ? (
        <div className="flex justify-end">
          <Button onClick={() => { setEditing(null); }}>Add cost</Button>
        </div>
      ) : null}
      {data.total === 0 ? (
        <EmptyState title="No costs yet" description="Freelancers, vendors and tools you pay for this project. They reduce its margin." />
      ) : (
        <>
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>Date</TableHead>
                <TableHead>Vendor</TableHead>
                <TableHead>Category</TableHead>
                <TableHead className="text-right">Amount</TableHead>
                {canWrite ? <TableHead className="text-right">Actions</TableHead> : null}
              </TableRow>
            </TableHeader>
            <TableBody>
              {data.items.map((c) => (
                <TableRow key={c.id}>
                  <TableCell>{c.incurred_on}</TableCell>
                  <TableCell>
                    <span className="font-medium">{c.vendor_name}</span>
                    {c.description ? <span className="block text-xs text-muted-foreground">{c.description}</span> : null}
                  </TableCell>
                  <TableCell>{LABELS[c.category]}</TableCell>
                  <TableCell className="text-right"><Money paise={c.amount_paise} /></TableCell>
                  {canWrite ? (
                    <TableCell className="space-x-1 text-right">
                      <Button variant="ghost" size="sm" onClick={() => { setEditing(c); }}>Edit</Button>
                      <ConfirmDialog
                        trigger={<Button variant="ghost" size="sm">Delete</Button>}
                        title="Delete this cost?"
                        description="It stops counting against this project's margin. The deletion is recorded in the audit log."
                        confirmLabel="Delete cost"
                        onConfirm={() => { remove.mutate(c.id); }}
                      />
                    </TableCell>
                  ) : null}
                </TableRow>
              ))}
            </TableBody>
          </Table>
          <div className="flex items-center justify-between text-sm text-muted-foreground">
            <span>Page {page} of {lastPage}</span>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" disabled={page <= 1} onClick={() => { setPage(page - 1); }}>Previous</Button>
              <Button variant="outline" size="sm" disabled={page >= lastPage} onClick={() => { setPage(page + 1); }}>Next</Button>
            </div>
          </div>
        </>
      )}
      <Sheet open={editing !== undefined} onOpenChange={(open) => { if (!open) setEditing(undefined); }}>
        <SheetContent>
          {editing !== undefined ? (
            <CostForm key={editing?.id ?? "new"} orgId={orgId} projectId={projectId} cost={editing} onDone={() => { setEditing(undefined); }} />
          ) : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function CostForm({ orgId, projectId, cost, onDone }: { orgId: string; projectId: string; cost: Cost | null; onDone: () => void }) {
  const save = useSaveCost(orgId, projectId, cost?.id ?? null);
  const { register, handleSubmit, setError, control, formState } = useForm<CostFormValues>({
    resolver: zodResolver(costFormSchema),
    defaultValues: costToForm(cost ?? undefined),
  });
  const { errors } = formState;
  const submit = handleSubmit(async (v) => {
    try {
      await save.mutateAsync({ ...v, description: v.description === "" ? null : v.description });
      onDone();
    } catch (error) {
      applyApiError(error, setError, ["vendor_name", "category", "description", "amount_paise", "incurred_on"]);
    }
  });
  return (
    <form onSubmit={submit} className="flex h-full flex-col" noValidate>
      <SheetHeader>
        <SheetTitle>{cost ? "Edit cost" : "Add cost"}</SheetTitle>
        <SheetDescription>An amount you paid for this project, excluding GST.</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 px-4">
        <FormField id="cost-vendor" label="Vendor or person" error={errors.vendor_name?.message}>
          {(a) => <Input {...a} {...register("vendor_name")} />}
        </FormField>
        <FormField id="cost-category" label="Category" error={errors.category?.message}>
          {(a) => (
            <Controller
              control={control}
              name="category"
              render={({ field }) => (
                <Select value={field.value} onValueChange={field.onChange}>
                  <SelectTrigger className="w-full" {...a}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    {COST_CATEGORIES.map((c) => <SelectItem key={c} value={c}>{LABELS[c]}</SelectItem>)}
                  </SelectContent>
                </Select>
              )}
            />
          )}
        </FormField>
        <FormField id="cost-amount" label="Amount" error={errors.amount_paise?.message}>
          {(a) => (
            <Controller
              control={control}
              name="amount_paise"
              render={({ field }) => <MoneyInput value={field.value} onChange={field.onChange} onBlur={field.onBlur} {...a} />}
            />
          )}
        </FormField>
        <FormField id="cost-date" label="Date" error={errors.incurred_on?.message}>
          {(a) => <DateInput {...a} {...register("incurred_on")} />}
        </FormField>
        <FormField id="cost-description" label="Note" error={errors.description?.message}>
          {(a) => <Input {...a} {...register("description")} />}
        </FormField>
        {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      </div>
      <SheetFooter>
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving..." : "Save cost"}</Button>
      </SheetFooter>
    </form>
  );
}
