import { z } from "zod";

const password = z.string().min(12, "Use at least 12 characters").max(128);

export const loginSchema = z.object({
  email: z.email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
export type LoginValues = z.infer<typeof loginSchema>;

export const signupSchema = z.object({
  full_name: z.string().trim().min(1, "Enter your name").max(200),
  org_name: z.string().trim().min(1, "Enter your organization name").max(200),
  email: z.email("Enter a valid email"),
  password,
});
export type SignupValues = z.infer<typeof signupSchema>;

export const acceptInviteSchema = z.object({
  full_name: z.string().trim().max(200),
  password,
});
export type AcceptInviteValues = z.infer<typeof acceptInviteSchema>;

/** Only same-site paths: stops a crafted ?redirect= from sending users elsewhere after login. */
export const safeRedirect = z
  .string()
  .refine((v) => v.startsWith("/") && !v.startsWith("//") && !v.includes("\\"))
  .optional()
  .catch(undefined);
