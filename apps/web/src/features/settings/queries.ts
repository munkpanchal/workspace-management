import { queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

const FIVE_MINUTES = 5 * 60_000;

export const settingsKeys = { all: (orgId: string) => ["org", orgId, "settings"] as const };

export const settingsQuery = (orgId: string) =>
  queryOptions({
    queryKey: settingsKeys.all(orgId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/settings", { params: { path: { org_id: orgId } } });
      if (!data) throw new Error("empty settings response");
      return data;
    },
    staleTime: FIVE_MINUTES,
  });
