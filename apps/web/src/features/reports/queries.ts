import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const reportKeys = {
  all: (orgId: string) => ["org", orgId, "reports"] as const,
  aging: (orgId: string, clientId: string | undefined) => [...reportKeys.all(orgId), "aging", clientId ?? "all"] as const,
};

export const agingQuery = (orgId: string, clientId?: string) =>
  queryOptions({
    queryKey: reportKeys.aging(orgId, clientId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/reports/aging", {
        params: { path: { org_id: orgId }, query: clientId ? { client_id: clientId } : {} },
      });
      if (!data) throw new Error("empty aging response");
      return data;
    },
  });
