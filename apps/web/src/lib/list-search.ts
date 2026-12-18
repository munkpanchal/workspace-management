import { z } from "zod";

// URL search params shared by every list. Bad values fall back to defaults instead of erroring.
export const listSearchShape = {
  page: z.number().int().min(1).default(1).catch(1),
  limit: z.number().int().min(1).max(100).default(25).catch(25),
  sort: z.string().max(30).optional().catch(undefined),
  q: z.string().max(100).optional().catch(undefined),
};
