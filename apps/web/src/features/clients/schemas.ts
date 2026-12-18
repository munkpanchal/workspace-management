import { z } from "zod";

import { bpsToInput, parsePercentToBps } from "@/lib/money";

import type { components } from "@workspace/api-client";

type Client = components["schemas"]["ClientOut"];
export type ClientBody = components["schemas"]["ClientCreate"];

// Everything is a string while editing; toClientBody converts on submit. The API re-validates
// all of it, so these checks only save a round trip.
export const clientFormSchema = z.object({
  name: z.string().trim().min(1, "Enter the client name").max(200),
  legal_name: z.string().trim().max(200),
  gstin: z.string().trim().refine((v) => v === "" || v.length === 15, "GSTIN has 15 characters"),
  pan: z.string().trim().refine((v) => v === "" || v.length === 10, "PAN has 10 characters"),
  state_code: z.string().trim().refine((v) => v === "" || /^\d{2}$/.test(v), "Two digits, for example 27"),
  billing_address: z.string().trim().max(1000),
  email: z.string().trim().refine((v) => v === "" || z.email().safeParse(v).success, "Enter a valid email"),
  payment_terms_days: z
    .string()
    .trim()
    .refine((v) => v === "" || (/^\d{1,3}$/.test(v) && Number(v) <= 365), "0 to 365 days"),
  default_tds_section: z.string().trim().max(50),
  default_tds_rate: z.string().trim().refine((v) => v === "" || parsePercentToBps(v) !== null, "0 to 100, up to two decimals"),
});
export type ClientFormValues = z.infer<typeof clientFormSchema>;

const orNull = (v: string): string | null => (v === "" ? null : v);

export function toClientBody(v: ClientFormValues): ClientBody {
  return {
    name: v.name,
    legal_name: orNull(v.legal_name),
    gstin: orNull(v.gstin.toUpperCase()),
    pan: orNull(v.pan.toUpperCase()),
    state_code: orNull(v.state_code),
    billing_address: orNull(v.billing_address),
    email: orNull(v.email),
    payment_terms_days: v.payment_terms_days === "" ? null : Number(v.payment_terms_days),
    default_tds_section: orNull(v.default_tds_section),
    default_tds_rate_bps: v.default_tds_rate === "" ? null : parsePercentToBps(v.default_tds_rate),
  };
}

export function clientToForm(c?: Client): ClientFormValues {
  return {
    name: c?.name ?? "",
    legal_name: c?.legal_name ?? "",
    gstin: c?.gstin ?? "",
    pan: c?.pan ?? "",
    state_code: c?.state_code ?? "",
    billing_address: c?.billing_address ?? "",
    email: c?.email ?? "",
    payment_terms_days: c?.payment_terms_days == null ? "" : String(c.payment_terms_days),
    default_tds_section: c?.default_tds_section ?? "",
    default_tds_rate: c?.default_tds_rate_bps == null ? "" : bpsToInput(c.default_tds_rate_bps),
  };
}

export const contactFormSchema = z.object({
  name: z.string().trim().min(1, "Enter a name").max(200),
  email: z.string().trim().refine((v) => v === "" || z.email().safeParse(v).success, "Enter a valid email"),
  phone: z.string().trim().max(30),
  is_primary: z.boolean(),
});
export type ContactFormValues = z.infer<typeof contactFormSchema>;

export const clientSearchSchema = z.object({
  page: z.number().int().min(1).default(1).catch(1),
  limit: z.number().int().min(1).max(100).default(25).catch(25),
  sort: z.string().max(30).optional().catch(undefined),
  q: z.string().max(100).optional().catch(undefined),
  status: z.enum(["active", "archived"]).optional().catch(undefined),
});
export type ClientSearch = z.infer<typeof clientSearchSchema>;
