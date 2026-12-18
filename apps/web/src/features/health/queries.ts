import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

// Key factory pattern; org-scoped keys (['org', orgId, ...]) start in Phase 1.
export const healthKeys = { all: ["health"] as const };

export const healthQuery = queryOptions({
  queryKey: healthKeys.all,
  queryFn: async () => {
    const { data } = await api.GET("/api/v1/healthz");
    if (!data) throw new Error("empty health response");
    return data;
  },
});
