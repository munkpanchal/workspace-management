import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { ProjectSearch } from "./schemas";

export interface CostFilters {
  page: number;
  limit: number;
}

export const projectKeys = {
  all: (orgId: string) => ["org", orgId, "projects"] as const,
  lists: (orgId: string) => [...projectKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: ProjectSearch) => [...projectKeys.lists(orgId), filters] as const,
  details: (orgId: string) => [...projectKeys.all(orgId), "detail"] as const,
  detail: (orgId: string, id: string) => [...projectKeys.details(orgId), id] as const,
  costs: (orgId: string, id: string, filters: CostFilters) => [...projectKeys.detail(orgId, id), "costs", filters] as const,
};

export const projectsQuery = (orgId: string, filters: ProjectSearch) =>
  queryOptions({
    queryKey: projectKeys.list(orgId, filters),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/projects", {
        params: { path: { org_id: orgId }, query: filters },
      });
      if (!data) throw new Error("empty projects response");
      return data;
    },
    placeholderData: keepPreviousData,
  });

export const projectQuery = (orgId: string, projectId: string) =>
  queryOptions({
    queryKey: projectKeys.detail(orgId, projectId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/projects/{project_id}", {
        params: { path: { org_id: orgId, project_id: projectId } },
      });
      if (!data) throw new Error("empty project response");
      return data;
    },
  });

export const costsQuery = (orgId: string, projectId: string, filters: CostFilters) =>
  queryOptions({
    queryKey: projectKeys.costs(orgId, projectId, filters),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/projects/{project_id}/costs", {
        params: { path: { org_id: orgId, project_id: projectId }, query: filters },
      });
      if (!data) throw new Error("empty costs response");
      return data;
    },
    placeholderData: keepPreviousData,
  });
