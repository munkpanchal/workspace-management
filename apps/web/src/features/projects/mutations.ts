import { useMutation, useQueryClient } from "@tanstack/react-query";

import { auditKeys } from "@/features/audit/queries";
import { reportKeys } from "@/features/reports/queries";
import { api } from "@/lib/api";

import { projectKeys } from "./queries";
import type { CostBody, ProjectCreateBody, ProjectPatchBody } from "./schemas";

export function useCreateProject(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ProjectCreateBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/projects", { params: { path: { org_id: orgId } }, body });
      if (!data) throw new Error("empty project response");
      return data;
    },
    onSuccess: (project) => {
      qc.setQueryData(projectKeys.detail(orgId, project.id), project);
      return qc.invalidateQueries({ queryKey: projectKeys.lists(orgId) });
    },
  });
}

export function useUpdateProject(orgId: string, projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ProjectPatchBody) => {
      const { data } = await api.PATCH("/api/v1/orgs/{org_id}/projects/{project_id}", {
        params: { path: { org_id: orgId, project_id: projectId } },
        body,
      });
      if (!data) throw new Error("empty project response");
      return data;
    },
    onSuccess: (project) => {
      qc.setQueryData(projectKeys.detail(orgId, projectId), project);
      return qc.invalidateQueries({ queryKey: projectKeys.lists(orgId) });
    },
  });
}

export function useDeleteProject(orgId: string, projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.DELETE("/api/v1/orgs/{org_id}/projects/{project_id}", {
        params: { path: { org_id: orgId, project_id: projectId } },
      });
    },
    onSuccess: () => {
      qc.removeQueries({ queryKey: projectKeys.detail(orgId, projectId) });
      return qc.invalidateQueries({ queryKey: projectKeys.lists(orgId) });
    },
  });
}

// A cost changes the project's cost total, so the detail (which holds the costs) and the lists
// (which show the total) both refresh. It also moves margin on the reports and adds an audit entry.
export function useSaveCost(orgId: string, projectId: string, costId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: CostBody) => {
      const path = { org_id: orgId, project_id: projectId };
      if (costId) {
        await api.PATCH("/api/v1/orgs/{org_id}/projects/{project_id}/costs/{cost_id}", { params: { path: { ...path, cost_id: costId } }, body });
      } else {
        await api.POST("/api/v1/orgs/{org_id}/projects/{project_id}/costs", { params: { path }, body });
      }
    },
    onSuccess: () =>
      Promise.all([
        qc.invalidateQueries({ queryKey: projectKeys.detail(orgId, projectId) }),
        qc.invalidateQueries({ queryKey: projectKeys.lists(orgId) }),
        qc.invalidateQueries({ queryKey: reportKeys.all(orgId) }),
        qc.invalidateQueries({ queryKey: auditKeys.all(orgId) }),
      ]),
  });
}

export function useDeleteCost(orgId: string, projectId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (costId: string) => {
      await api.DELETE("/api/v1/orgs/{org_id}/projects/{project_id}/costs/{cost_id}", {
        params: { path: { org_id: orgId, project_id: projectId, cost_id: costId } },
      });
    },
    onSuccess: () =>
      Promise.all([
        qc.invalidateQueries({ queryKey: projectKeys.detail(orgId, projectId) }),
        qc.invalidateQueries({ queryKey: projectKeys.lists(orgId) }),
        qc.invalidateQueries({ queryKey: reportKeys.all(orgId) }),
        qc.invalidateQueries({ queryKey: auditKeys.all(orgId) }),
      ]),
  });
}
