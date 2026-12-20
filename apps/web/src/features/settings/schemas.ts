import { z } from "zod";

import { bpsToInput, parsePercentToBps } from "@/lib/money";

import type { components } from "@workspace/api-client";

type Settings = components["schemas"]["SettingsOut"];
export type SettingsBody = components["schemas"]["SettingsUpdate"];

export const settingsFormSchema = z.object({
  name: z.string().trim().min(1, "Enter the organization name").max(200),
  legal_name: z.string().trim().max(200),
  gstin: z.string().trim().refine((v) => v === "" || v.length === 15, "GSTIN has 15 characters"),
  pan: z.string().trim().refine((v) => v === "" || v.length === 10, "PAN has 10 characters"),
  state_code: z.string().trim().refine((v) => v === "" || /^\d{2}$/.test(v), "Two digits, for example 27"),
  address: z.string().trim().max(1000),
  invoice_prefix: z.string().trim().refine((v) => v === "" || /^[A-Za-z0-9]{2,4}$/.test(v), "2 to 4 letters or digits"),
  default_payment_terms_days: z.string().trim().refine((v) => /^\d{1,3}$/.test(v) && Number(v) <= 365, "0 to 365 days"),
  default_gst_rate: z.string().trim().refine((v) => parsePercentToBps(v) !== null, "0 to 100, up to two decimals"),
  default_sac: z.string().trim().refine((v) => v === "" || /^\d{4,8}$/.test(v), "4 to 8 digits"),
  bank_details: z.string().trim().max(2000),
  invoice_footer: z.string().trim().max(1000),
  brand_color: z.string().trim().refine((v) => v === "" || /^#[0-9a-fA-F]{6}$/.test(v), "Use a hex colour such as #F6D246"),
  website: z.string().trim().max(120).refine((v) => v === "" || /^[A-Za-z0-9./:_~%-]+$/.test(v), "Letters, digits and . / : - _ only"),
  contact_phone: z.string().trim().refine((v) => v === "" || /^[0-9+() -]{5,30}$/.test(v), "Digits, spaces, + ( ) - only"),
  contact_email: z.string().trim().max(200).refine((v) => v === "" || /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(v), "Enter a valid email"),
  signatory_name: z.string().trim().max(120),
});
export type SettingsFormValues = z.infer<typeof settingsFormSchema>;

const orNull = (v: string): string | null => (v === "" ? null : v);

export function toSettingsBody(v: SettingsFormValues): SettingsBody {
  return {
    name: v.name,
    legal_name: orNull(v.legal_name),
    gstin: orNull(v.gstin.toUpperCase()),
    pan: orNull(v.pan.toUpperCase()),
    state_code: orNull(v.state_code),
    address: orNull(v.address),
    invoice_prefix: orNull(v.invoice_prefix.toUpperCase()),
    default_payment_terms_days: Number(v.default_payment_terms_days),
    default_gst_rate_bps: parsePercentToBps(v.default_gst_rate) ?? 1800,
    default_sac: orNull(v.default_sac),
    bank_details: orNull(v.bank_details),
    invoice_footer: orNull(v.invoice_footer),
    brand_color: orNull(v.brand_color),
    website: orNull(v.website),
    contact_phone: orNull(v.contact_phone),
    contact_email: orNull(v.contact_email),
    signatory_name: orNull(v.signatory_name),
  };
}

export function settingsToForm(s: Settings): SettingsFormValues {
  return {
    name: s.name,
    legal_name: s.legal_name ?? "",
    gstin: s.gstin ?? "",
    pan: s.pan ?? "",
    state_code: s.state_code ?? "",
    address: s.address ?? "",
    invoice_prefix: s.invoice_prefix ?? "",
    default_payment_terms_days: String(s.default_payment_terms_days),
    default_gst_rate: bpsToInput(s.default_gst_rate_bps),
    default_sac: s.default_sac ?? "",
    bank_details: s.bank_details ?? "",
    invoice_footer: s.invoice_footer ?? "",
    brand_color: s.brand_color ?? "",
    website: s.website ?? "",
    contact_phone: s.contact_phone ?? "",
    contact_email: s.contact_email ?? "",
    signatory_name: s.signatory_name ?? "",
  };
}
