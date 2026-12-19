import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { RetainerSearch } from "./schemas";

export const retainerKeys = {
  all: (orgId: string) => ["org", orgId, "retainers"] as const,
  lists: (orgId: string) => [...retainerKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: RetainerSearch) => [...retainerKeys.lists(orgId), filters] as const,
  missed: (orgId: string) => [...retainerKeys.all(orgId), "missed"] as const,
  detail: (orgId: string, id: string) => [...retainerKeys.all(orgId), "detail", id] as const,
  // Under detail, so refreshing a retainer refreshes its months.
  periods: (orgId: string, id: string) => [...retainerKeys.detail(orgId, id), "periods"] as const,
};

export const retainersQuery = (orgId: string, filters: RetainerSearch) =>
  queryOptions({
    queryKey: retainerKeys.list(orgId, filters),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/retainers", {
        params: { path: { org_id: orgId }, query: { ...filters, limit: 100, sort: "title" } },
      });
      if (!data) throw new Error("empty retainers response");
      return data;
    },
  });

export const retainerQuery = (orgId: string, retainerId: string) =>
  queryOptions({
    queryKey: retainerKeys.detail(orgId, retainerId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/retainers/{retainer_id}", {
        params: { path: { org_id: orgId, retainer_id: retainerId } },
      });
      if (!data) throw new Error("empty retainer response");
      return data;
    },
  });

export const periodsQuery = (orgId: string, retainerId: string) =>
  queryOptions({
    queryKey: retainerKeys.periods(orgId, retainerId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/retainers/{retainer_id}/periods", {
        params: { path: { org_id: orgId, retainer_id: retainerId } },
      });
      if (!data) throw new Error("empty periods response");
      return data;
    },
  });

export const missedQuery = (orgId: string) =>
  queryOptions({
    queryKey: retainerKeys.missed(orgId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/retainers/missed", {
        params: { path: { org_id: orgId } },
      });
      if (!data) throw new Error("empty missed response");
      return data;
    },
  });
