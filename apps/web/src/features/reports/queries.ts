import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const reportKeys = {
  all: (orgId: string) => ["org", orgId, "reports"] as const,
  aging: (orgId: string, clientId: string | undefined) => [...reportKeys.all(orgId), "aging", clientId ?? "all"] as const,
  revenue: (orgId: string) => [...reportKeys.all(orgId), "revenue"] as const,
  margin: (orgId: string) => [...reportKeys.all(orgId), "margin"] as const,
  retainers: (orgId: string) => [...reportKeys.all(orgId), "retainers"] as const,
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

// The server defaults to the twelve months ending this month, so the client never has to guess
// the current date or time zone.
export const revenueQuery = (orgId: string) =>
  queryOptions({
    queryKey: reportKeys.revenue(orgId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/reports/revenue", { params: { path: { org_id: orgId } } });
      if (!data) throw new Error("empty revenue response");
      return data;
    },
  });

export const marginQuery = (orgId: string) =>
  queryOptions({
    queryKey: reportKeys.margin(orgId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/reports/margin", { params: { path: { org_id: orgId } } });
      if (!data) throw new Error("empty margin response");
      return data;
    },
  });

export const retainerReportQuery = (orgId: string) =>
  queryOptions({
    queryKey: reportKeys.retainers(orgId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/reports/retainers", { params: { path: { org_id: orgId } } });
      if (!data) throw new Error("empty retainer report response");
      return data;
    },
  });
