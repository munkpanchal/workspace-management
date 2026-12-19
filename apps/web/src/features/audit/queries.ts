import { infiniteQueryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

export const auditKeys = {
  all: (orgId: string) => ["org", orgId, "audit"] as const,
  feed: (orgId: string, entityType: EntityType | undefined) => [...auditKeys.all(orgId), "feed", entityType ?? "all"] as const,
};

export const ENTITY_TYPES = ["invoice", "credit_note", "payment", "payment_allocation", "retainer", "project_cost", "org_settings", "membership"] as const;
export type EntityType = (typeof ENTITY_TYPES)[number];

// The API pages with a keyset cursor, so a newer row never shifts an older page.
export const auditFeedQuery = (orgId: string, entityType: EntityType | undefined) =>
  infiniteQueryOptions({
    queryKey: auditKeys.feed(orgId, entityType),
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/audit-log", {
        params: {
          path: { org_id: orgId },
          query: { limit: 50, ...(entityType ? { entity_type: entityType } : {}), ...(pageParam ? { cursor: pageParam } : {}) },
        },
      });
      if (!data) throw new Error("empty audit response");
      return data;
    },
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });
