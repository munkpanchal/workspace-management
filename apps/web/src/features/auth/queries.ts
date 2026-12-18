import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

const FIVE_MINUTES = 5 * 60_000;

// Not org-scoped: it lists the user's organizations. Cleared on logout and sign-in.
export const authKeys = { me: ["me"] as const };

export const meQuery = queryOptions({
  queryKey: authKeys.me,
  queryFn: async () => {
    const { data } = await api.GET("/api/v1/me");
    if (!data) throw new Error("empty /me response");
    return data;
  },
  staleTime: FIVE_MINUTES,
});
