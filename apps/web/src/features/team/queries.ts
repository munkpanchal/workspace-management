import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

export interface TeamFilters {
  page: number;
  limit: number;
}

// Every key starts with ['org', orgId, ...] so invalidating a prefix never crosses tenants.
export const teamKeys = {
  all: (orgId: string) => ["org", orgId, "team"] as const,
  lists: (orgId: string) => [...teamKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: TeamFilters) => [...teamKeys.lists(orgId), filters] as const,
};

export const membersQuery = (orgId: string, filters: TeamFilters) =>
  queryOptions({
    queryKey: teamKeys.list(orgId, filters),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/members", {
        params: { path: { org_id: orgId }, query: filters },
      });
      if (!data) throw new Error("empty members response");
      return data;
    },
    placeholderData: keepPreviousData,
  });
