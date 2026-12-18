import { zodResolver } from "@hookform/resolvers/zod";
import { useSuspenseQuery } from "@tanstack/react-query";
import type { components } from "@workspace/api-client";
import { Badge } from "@workspace/ui/components/badge";
import { Button } from "@workspace/ui/components/button";
import { Checkbox } from "@workspace/ui/components/checkbox";
import { Input } from "@workspace/ui/components/input";
import { Label } from "@workspace/ui/components/label";
import {
  Sheet,
  SheetContent,
  SheetDescription,
  SheetFooter,
  SheetHeader,
  SheetTitle,
} from "@workspace/ui/components/sheet";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { useState } from "react";
import { Controller, useForm } from "react-hook-form";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState } from "@/components/EmptyState";
import { FormField } from "@/components/FormField";
import { applyApiError } from "@/lib/form-errors";

import { useDeleteContact, useSaveContact } from "../mutations";
import { contactsQuery } from "../queries";
import { contactFormSchema, type ContactFormValues } from "../schemas";

type Contact = components["schemas"]["ContactOut"];

export function ContactsPanel({ orgId, clientId, canWrite }: { orgId: string; clientId: string; canWrite: boolean }) {
  const { data: contacts } = useSuspenseQuery(contactsQuery(orgId, clientId));
  const remove = useDeleteContact(orgId, clientId);
  // `editing`: undefined closed, null creating, otherwise the contact being edited.
  const [editing, setEditing] = useState<Contact | null | undefined>(undefined);

  return (
    <div className="space-y-4">
      {canWrite ? (
        <div className="flex justify-end">
          <Button onClick={() => { setEditing(null); }}>Add contact</Button>
        </div>
      ) : null}
      {contacts.length === 0 ? (
        <EmptyState title="No contacts yet" description="Add the people you deal with at this client." />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Name</TableHead>
              <TableHead>Email</TableHead>
              <TableHead>Phone</TableHead>
              {canWrite ? <TableHead className="text-right">Actions</TableHead> : null}
            </TableRow>
          </TableHeader>
          <TableBody>
            {contacts.map((c) => (
              <TableRow key={c.id}>
                <TableCell className="font-medium">
                  {c.name} {c.is_primary ? <Badge variant="secondary" className="ml-2">Primary</Badge> : null}
                </TableCell>
                <TableCell>{c.email ?? ""}</TableCell>
                <TableCell>{c.phone ?? ""}</TableCell>
                {canWrite ? (
                  <TableCell className="space-x-1 text-right">
                    <Button variant="ghost" size="sm" onClick={() => { setEditing(c); }}>Edit</Button>
                    <ConfirmDialog
                      trigger={<Button variant="ghost" size="sm">Delete</Button>}
                      title={`Delete ${c.name}?`}
                      description="This removes the contact from this client. It cannot be undone."
                      confirmLabel="Delete contact"
                      onConfirm={() => { remove.mutate(c.id); }}
                    />
                  </TableCell>
                ) : null}
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <Sheet open={editing !== undefined} onOpenChange={(open) => { if (!open) setEditing(undefined); }}>
        <SheetContent>
          {editing !== undefined ? (
            <ContactForm
              // Seeded once per contact, never overwritten by a background refetch.
              key={editing?.id ?? "new"}
              orgId={orgId}
              clientId={clientId}
              contact={editing}
              onDone={() => { setEditing(undefined); }}
            />
          ) : null}
        </SheetContent>
      </Sheet>
    </div>
  );
}

function ContactForm({ orgId, clientId, contact, onDone }: { orgId: string; clientId: string; contact: Contact | null; onDone: () => void }) {
  const save = useSaveContact(orgId, clientId, contact?.id ?? null);
  const { register, handleSubmit, setError, control, formState } = useForm<ContactFormValues>({
    resolver: zodResolver(contactFormSchema),
    defaultValues: { name: contact?.name ?? "", email: contact?.email ?? "", phone: contact?.phone ?? "", is_primary: contact?.is_primary ?? false },
  });
  const { errors } = formState;
  const submit = handleSubmit(async (values) => {
    try {
      await save.mutateAsync(values);
      onDone();
    } catch (error) {
      applyApiError(error, setError, ["name", "email", "phone"]);
    }
  });
  return (
    <form onSubmit={submit} className="flex h-full flex-col" noValidate>
      <SheetHeader>
        <SheetTitle>{contact ? "Edit contact" : "Add contact"}</SheetTitle>
        <SheetDescription>People you invoice or talk to at this client.</SheetDescription>
      </SheetHeader>
      <div className="flex-1 space-y-4 px-4">
        <FormField id="contact-name" label="Name" error={errors.name?.message}>
          {(a) => <Input {...a} {...register("name")} />}
        </FormField>
        <FormField id="contact-email" label="Email" error={errors.email?.message}>
          {(a) => <Input type="email" {...a} {...register("email")} />}
        </FormField>
        <FormField id="contact-phone" label="Phone" error={errors.phone?.message}>
          {(a) => <Input type="tel" {...a} {...register("phone")} />}
        </FormField>
        <div className="flex items-center gap-2">
          <Controller
            control={control}
            name="is_primary"
            render={({ field }) => (
              <Checkbox id="contact-primary" checked={field.value} onCheckedChange={(v) => { field.onChange(v === true); }} />
            )}
          />
          <Label htmlFor="contact-primary">Primary contact</Label>
        </div>
        {errors.root ? <p role="alert" className="text-sm text-destructive">{errors.root.message}</p> : null}
      </div>
      <SheetFooter>
        <Button type="submit" disabled={save.isPending}>{save.isPending ? "Saving..." : "Save contact"}</Button>
      </SheetFooter>
    </form>
  );
}
