import { z } from "zod";

import type { components } from "@workspace/api-client";

type Project = components["schemas"]["ProjectOut"];
export type ProjectCreateBody = components["schemas"]["ProjectCreate"];
export type ProjectPatchBody = components["schemas"]["ProjectPatch"];
export type CostBody = components["schemas"]["CostCreate"];
type Cost = components["schemas"]["CostOut"];

export const BILLING_TYPES = ["fixed", "retainer"] as const;
export const STATUSES = ["active", "on_hold", "completed", "cancelled"] as const;
export const COST_CATEGORIES = ["freelancer", "vendor", "tool", "other"] as const;

export const LABELS: Record<string, string> = {
  fixed: "Fixed fee",
  retainer: "Retainer",
  active: "Active",
  on_hold: "On hold",
  completed: "Completed",
  cancelled: "Cancelled",
  freelancer: "Freelancer",
  vendor: "Vendor",
  tool: "Tool",
  other: "Other",
};

const money = z.number({ error: "Enter an amount like 15000 or 15000.50" }).int().min(0);

export const projectFormSchema = z
  .object({
    client_id: z.string().min(1, "Choose a client"),
    code: z.string().trim().min(2, "At least 2 characters").max(20),
    name: z.string().trim().min(1, "Enter the project name").max(200),
    billing_type: z.enum(BILLING_TYPES),
    status: z.enum(STATUSES),
    budget_paise: money,
    start_date: z.string(),
    end_date: z.string(),
  })
  .refine((v) => v.start_date === "" || v.end_date === "" || v.end_date >= v.start_date, {
    path: ["end_date"],
    error: "End date cannot be before the start date",
  });
export type ProjectFormValues = z.infer<typeof projectFormSchema>;

const orNull = (v: string): string | null => (v === "" ? null : v);

export function toProjectBody(v: ProjectFormValues): ProjectCreateBody {
  return { ...v, start_date: orNull(v.start_date), end_date: orNull(v.end_date) };
}

export function projectToForm(p?: Project, clientId?: string): ProjectFormValues {
  return {
    client_id: p?.client_id ?? clientId ?? "",
    code: p?.code ?? "",
    name: p?.name ?? "",
    billing_type: p?.billing_type ?? "fixed",
    status: p?.status ?? "active",
    budget_paise: p?.budget_paise ?? 0,
    start_date: p?.start_date ?? "",
    end_date: p?.end_date ?? "",
  };
}

export const costFormSchema = z.object({
  vendor_name: z.string().trim().min(1, "Enter the vendor or person").max(200),
  category: z.enum(COST_CATEGORIES),
  description: z.string().trim().max(500),
  amount_paise: z.number({ error: "Enter an amount like 15000 or 15000.50" }).int().min(1, "Must be more than zero"),
  incurred_on: z.string().min(1, "Choose the date"),
});
export type CostFormValues = z.infer<typeof costFormSchema>;

export function costToForm(c?: Cost): CostFormValues {
  return {
    vendor_name: c?.vendor_name ?? "",
    category: c?.category ?? "freelancer",
    description: c?.description ?? "",
    amount_paise: c?.amount_paise ?? (undefined as unknown as number),
    incurred_on: c?.incurred_on ?? "",
  };
}

export const projectSearchSchema = z.object({
  page: z.number().int().min(1).default(1).catch(1),
  limit: z.number().int().min(1).max(100).default(25).catch(25),
  sort: z.string().max(30).optional().catch(undefined),
  q: z.string().max(100).optional().catch(undefined),
  status: z.enum(STATUSES).optional().catch(undefined),
  billing_type: z.enum(BILLING_TYPES).optional().catch(undefined),
  client_id: z.uuid().optional().catch(undefined),
});
export type ProjectSearch = z.infer<typeof projectSearchSchema>;
