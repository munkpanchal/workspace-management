import { z } from "zod";

import type { components } from "@workspace/api-client";

import { bpsToInput, parsePercentToBps } from "@/lib/money";
import { parseQuantityMilli } from "@/lib/gst";

type Invoice = components["schemas"]["InvoiceOut"];
export type InvoiceCreateBody = components["schemas"]["InvoiceCreate"];
export type InvoicePatchBody = components["schemas"]["InvoicePatch"];
type LineBody = components["schemas"]["LineIn"];

export const lineSchema = z.object({
  project_id: z.string(), // "" means no project
  description: z.string().trim().min(1, "Describe the work").max(500),
  sac_code: z.string().trim().refine((v) => v === "" || /^\d{4,8}$/.test(v), "4 to 8 digits"),
  quantity: z.string().refine((v) => parseQuantityMilli(v) !== null, "Up to 3 decimals, more than 0"),
  unit_price_paise: z.number({ error: "Enter an amount like 15000 or 15000.50" }).int().min(0),
  gst_rate: z.string().refine((v) => parsePercentToBps(v) !== null, "0 to 100"),
});
export type LineFormValues = z.infer<typeof lineSchema>;

export const invoiceFormSchema = z
  .object({
    client_id: z.string().min(1, "Choose a client"),
    place_of_supply_state_code: z.string().refine((v) => /^\d{2}$/.test(v), "Two digits, for example 27"),
    issue_date: z.string(),
    due_date: z.string(),
    reverse_charge: z.boolean(),
    notes: z.string().trim().max(2000),
    lines: z.array(lineSchema).max(100),
  })
  .refine((v) => v.issue_date === "" || v.due_date === "" || v.due_date >= v.issue_date, {
    path: ["due_date"],
    error: "Due date cannot be before the issue date",
  });
export type InvoiceFormValues = z.infer<typeof invoiceFormSchema>;

const orNull = (v: string): string | null => (v === "" ? null : v);

function toLine(l: LineFormValues): LineBody {
  return {
    project_id: orNull(l.project_id),
    description: l.description,
    sac_code: orNull(l.sac_code),
    quantity: l.quantity.trim(),
    unit_price_paise: l.unit_price_paise,
    gst_rate_bps: parsePercentToBps(l.gst_rate) ?? 0,
  };
}

export function toCreateBody(v: InvoiceFormValues): InvoiceCreateBody {
  return {
    client_id: v.client_id,
    place_of_supply_state_code: v.place_of_supply_state_code,
    issue_date: orNull(v.issue_date),
    due_date: orNull(v.due_date),
    reverse_charge: v.reverse_charge,
    notes: orNull(v.notes),
    lines: v.lines.map(toLine),
  };
}

export function toPatchBody(v: InvoiceFormValues): InvoicePatchBody {
  // The client is fixed once the invoice exists, so it is not part of the patch.
  const body = toCreateBody(v);
  return {
    place_of_supply_state_code: body.place_of_supply_state_code,
    issue_date: body.issue_date,
    due_date: body.due_date,
    reverse_charge: body.reverse_charge,
    notes: body.notes,
    lines: body.lines,
  };
}

export function newLine(defaults: { rateBps: number; sac: string | null }): LineFormValues {
  return {
    project_id: "",
    description: "",
    sac_code: defaults.sac ?? "",
    quantity: "1",
    unit_price_paise: undefined as unknown as number,
    gst_rate: bpsToInput(defaults.rateBps),
  };
}

export function invoiceToForm(i: Invoice): InvoiceFormValues {
  return {
    client_id: i.client_id,
    place_of_supply_state_code: i.place_of_supply_state_code,
    issue_date: i.issue_date ?? "",
    due_date: i.due_date ?? "",
    reverse_charge: i.reverse_charge,
    notes: i.notes ?? "",
    lines: i.lines.map((l) => ({
      project_id: l.project_id ?? "",
      description: l.description,
      sac_code: l.sac_code ?? "",
      quantity: l.quantity.replace(/\.?0+$/, "") || "0",
      unit_price_paise: l.unit_price_paise,
      gst_rate: bpsToInput(l.gst_rate_bps),
    })),
  };
}

export const invoiceSearchSchema = z.object({
  status: z.enum(["draft", "issued", "void"]).optional().catch(undefined),
  client_id: z.uuid().optional().catch(undefined),
  from_retainer: z.boolean().optional().catch(undefined),
  q: z.string().max(50).optional().catch(undefined),
  // Opaque keyset cursor from the previous page.
  cursor: z.string().max(200).optional().catch(undefined),
});
export type InvoiceSearch = z.infer<typeof invoiceSearchSchema>;

export const sendSchema = z.object({
  to: z.string().refine(
    (v) => {
      const parts = v.split(",").map((s) => s.trim()).filter(Boolean);
      return parts.length >= 1 && parts.length <= 5 && parts.every((p) => z.email().safeParse(p).success);
    },
    "Enter 1 to 5 valid email addresses, separated by commas",
  ),
  message: z.string().trim().max(2000),
});
export type SendFormValues = z.infer<typeof sendSchema>;

export const voidSchema = z.object({ reason: z.string().trim().min(3, "Give a reason (at least 3 characters)").max(500) });
export type VoidFormValues = z.infer<typeof voidSchema>;
