import { z } from "zod";

import type { components } from "@workspace/api-client";

export type PaymentCreateBody = components["schemas"]["PaymentCreate"];
export type AllocationBody = components["schemas"]["AllocationIn"];
export type CreditNoteBody = components["schemas"]["CreditNoteCreate"];
type Invoice = components["schemas"]["InvoiceSummary"];

export const METHODS = ["bank_transfer", "upi", "cheque", "cash", "other"] as const;
export const METHOD_LABELS: Record<(typeof METHODS)[number], string> = {
  bank_transfer: "Bank transfer",
  upi: "UPI",
  cheque: "Cheque",
  cash: "Cash",
  other: "Other",
};

export const paymentFormSchema = z.object({
  client_id: z.string().min(1, "Choose a client"),
  received_on: z.string().min(1, "Enter the date received"),
  method: z.enum(METHODS),
  reference: z.string().trim().max(100),
  amount_paise: z.number({ error: "Enter an amount like 50000 or 50000.50" }).int().min(1, "Must be more than zero"),
  notes: z.string().trim().max(1000),
});
export type PaymentFormValues = z.infer<typeof paymentFormSchema>;

export const creditNoteFormSchema = z.object({
  taxable_paise: z.number({ error: "Enter an amount like 5000 or 5000.50" }).int().min(1, "Must be more than zero"),
  gst_rate: z.string().refine((v) => /^\d{1,3}(\.\d{1,2})?$/.test(v) && Number(v) <= 100, "0 to 100"),
  reason: z.string().trim().min(3, "Give a reason, at least 3 characters").max(500),
});
export type CreditNoteFormValues = z.infer<typeof creditNoteFormSchema>;

export const paymentSearchSchema = z.object({
  cursor: z.string().max(200).optional().catch(undefined),
  client_id: z.uuid().optional().catch(undefined),
});
export type PaymentSearch = z.infer<typeof paymentSearchSchema>;

/** What the user typed against one invoice. Blank means not applied. */
export interface AllocationDraft {
  cash: number | undefined;
  tds: number | undefined;
}

export function toAllocations(drafts: Record<string, AllocationDraft>): AllocationBody[] {
  return Object.entries(drafts)
    .map(([invoice_id, d]) => ({ invoice_id, cash_paise: d.cash ?? 0, tds_paise: d.tds ?? 0 }))
    .filter((a) => a.cash_paise + a.tds_paise > 0);
}

/** The API checks the same rules under row locks; this only saves a round trip for typos. */
export function checkAllocations(
  amountPaise: number | undefined,
  open: readonly Pick<Invoice, "id" | "number" | "outstanding_paise">[],
  drafts: Record<string, AllocationDraft>,
): string | null {
  const cash = toAllocations(drafts).reduce((sum, a) => sum + a.cash_paise, 0);
  if (amountPaise !== undefined && cash > amountPaise) return "The cash applied is more than the payment amount";
  for (const a of toAllocations(drafts)) {
    const inv = open.find((i) => i.id === a.invoice_id);
    if (inv?.outstanding_paise != null && a.cash_paise + a.tds_paise > inv.outstanding_paise) {
      return `More than is outstanding on ${inv.number ?? "an invoice"}`;
    }
  }
  return null;
}
