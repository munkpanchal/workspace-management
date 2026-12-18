import { z } from "zod";

export const ROLES = ["owner", "admin", "finance", "project_manager", "viewer"] as const;

export const inviteSchema = z.object({
  email: z.email("Enter a valid email"),
  role: z.enum(ROLES),
});
export type InviteValues = z.infer<typeof inviteSchema>;

export const teamSearchSchema = z.object({
  page: z.number().int().min(1).default(1).catch(1),
  limit: z.number().int().min(1).max(100).default(25).catch(25),
});
