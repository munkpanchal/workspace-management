import type { components } from "@workspace/api-client";

import { can, type Role } from "@/lib/permissions";

import { SendDialog, VoidDialog } from "./InvoiceActions";

type Invoice = components["schemas"]["InvoiceOut"];

/** Send and void apply to issued invoices only; each is hidden unless the role may use it. */
export function InvoiceActions({ orgId, invoice, role, clientEmail }: { orgId: string; invoice: Invoice; role: Role; clientEmail: string }) {
  if (invoice.status !== "issued" || invoice.number === null) return null;
  return (
    <>
      {can(role, "invoice:issue") ? <SendDialog orgId={orgId} invoiceId={invoice.id} number={invoice.number} defaultTo={clientEmail} /> : null}
      {can(role, "invoice:void") ? <VoidDialog orgId={orgId} invoiceId={invoice.id} number={invoice.number} /> : null}
    </>
  );
}
