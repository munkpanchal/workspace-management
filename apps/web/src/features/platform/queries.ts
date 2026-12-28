import { keepPreviousData, queryOptions, useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

export interface PlatformSearch {
  page: number;
  limit: number;
  q?: string | undefined;
}

export const platformKeys = {
  all: ["platform"] as const,
  orgs: (search: PlatformSearch) => [...platformKeys.all, "orgs", search] as const,
};

export const platformOrgsQuery = (search: PlatformSearch) =>
  queryOptions({
    queryKey: platformKeys.orgs(search),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/platform/organizations", {
        params: { query: { page: search.page, limit: search.limit, ...(search.q ? { q: search.q } : {}) } },
      });
      if (!data) throw new Error("empty organizations response");
      return data;
    },
    placeholderData: keepPreviousData,
  });

export function useSetSuspended() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async ({ orgId, suspend }: { orgId: string; suspend: boolean }) => {
      const options = { params: { path: { org_id: orgId } } };
      await (suspend
        ? api.POST("/api/v1/platform/organizations/{org_id}/suspend", options)
        : api.POST("/api/v1/platform/organizations/{org_id}/reactivate", options));
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: platformKeys.all }),
  });
}
