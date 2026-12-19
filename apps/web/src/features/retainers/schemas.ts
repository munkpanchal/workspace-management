import { z } from "zod";

import type { components } from "@workspace/api-client";

import { bpsToInput, parsePercentToBps } from "@/lib/money";

type Retainer = components["schemas"]["RetainerOut"];
export type RetainerCreateBody = components["schemas"]["RetainerCreate"];
export type RetainerPatchBody = components["schemas"]["RetainerPatch"];
export type RetainerStatus = Retainer["status"];

export const retainerFormSchema = z
  .object({
    client_id: z.string().min(1, "Choose a client"),
    project_id: z.string(), // "" means no project
    title: z.string().trim().min(1, "Give the retainer a title").max(200),
    monthly_amount_paise: z.number({ error: "Enter an amount like 50000 or 50000.50" }).int().min(1, "Must be more than zero"),
    gst_rate: z.string().refine((v) => parsePercentToBps(v) !== null, "0 to 100"),
    sac_code: z.string().trim().refine((v) => v === "" || /^\d{4,8}$/.test(v), "4 to 8 digits"),
    billing_day: z.string().refine((v) => /^\d{1,2}$/.test(v) && Number(v) >= 1 && Number(v) <= 28, "A day from 1 to 28"),
    start_date: z.string().min(1, "Enter the first month"),
    end_date: z.string(),
    auto_issue: z.boolean(),
  })
  .refine((v) => v.end_date === "" || v.end_date >= v.start_date, {
    path: ["end_date"],
    error: "End date cannot be before the start date",
  });
export type RetainerFormValues = z.infer<typeof retainerFormSchema>;

const orNull = (v: string): string | null => (v === "" ? null : v);

export const emptyRetainer = (clientId: string, rateBps: number, sac: string | null): Omit<RetainerFormValues, "monthly_amount_paise"> => ({
  client_id: clientId,
  project_id: "",
  title: "",
  gst_rate: bpsToInput(rateBps),
  sac_code: sac ?? "",
  billing_day: "1",
  start_date: new Date().toLocaleDateString("en-CA").slice(0, 8) + "01",
  end_date: "",
  auto_issue: false,
});

export function retainerToForm(r: Retainer): RetainerFormValues {
  return {
    client_id: r.client_id,
    project_id: r.project_id ?? "",
    title: r.title,
    monthly_amount_paise: r.monthly_amount_paise,
    gst_rate: bpsToInput(r.gst_rate_bps),
    sac_code: r.sac_code ?? "",
    billing_day: String(r.billing_day),
    start_date: r.start_date,
    end_date: r.end_date ?? "",
    auto_issue: r.auto_issue,
  };
}

export function toCreateBody(v: RetainerFormValues): RetainerCreateBody {
  return {
    client_id: v.client_id,
    project_id: orNull(v.project_id),
    title: v.title,
    monthly_amount_paise: v.monthly_amount_paise,
    gst_rate_bps: parsePercentToBps(v.gst_rate) ?? 0,
    sac_code: orNull(v.sac_code),
    billing_day: Number(v.billing_day),
    start_date: v.start_date,
    end_date: orNull(v.end_date),
    auto_issue: v.auto_issue,
  };
}

/** The client never changes; the start date is sent only while nothing has been billed. */
export function toPatchBody(v: RetainerFormValues, startLocked: boolean): RetainerPatchBody {
  const b = toCreateBody(v);
  return {
    project_id: b.project_id,
    title: b.title,
    monthly_amount_paise: b.monthly_amount_paise,
    gst_rate_bps: b.gst_rate_bps,
    sac_code: b.sac_code,
    billing_day: b.billing_day,
    ...(startLocked ? {} : { start_date: b.start_date }),
    end_date: b.end_date,
    auto_issue: b.auto_issue,
  };
}

export const retainerSearchSchema = z.object({
  status: z.enum(["active", "paused", "ended"]).optional().catch(undefined),
});
export type RetainerSearch = z.infer<typeof retainerSearchSchema>;

/** "2026-04-01" -> "April 2026", without a timezone shifting the day. */
export function periodLabel(periodStart: string): string {
  return new Date(`${periodStart}T00:00:00Z`).toLocaleDateString("en-IN", { month: "long", year: "numeric", timeZone: "UTC" });
}
