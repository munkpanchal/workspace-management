import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { auditKeys } from "@/features/audit/queries";
import { clientKeys } from "@/features/clients/queries";
import { invoiceKeys } from "@/features/invoices/queries";
import { reportKeys } from "@/features/reports/queries";
import { api } from "@/lib/api";

import { retainerKeys } from "./queries";
import type { RetainerCreateBody, RetainerPatchBody } from "./schemas";

// A retainer change can add or remove drafts (bill a month) and changes what the review inbox and
// the client page show, so those refresh too. Every hook returns its invalidation so buttons stay
// pending until the fresh data is in.
function refresh(qc: QueryClient, orgId: string) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: retainerKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: invoiceKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: clientKeys.details(orgId) }),
    // Pausing, ending or changing an amount moves the MRR report.
    qc.invalidateQueries({ queryKey: reportKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: auditKeys.all(orgId) }),
  ]);
}

const path = (orgId: string, retainerId: string) => ({ params: { path: { org_id: orgId, retainer_id: retainerId } } });

export function useCreateRetainer(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: RetainerCreateBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/retainers", { params: { path: { org_id: orgId } }, body });
      if (!data) throw new Error("empty retainer response");
      return data;
    },
    onSuccess: () => refresh(qc, orgId),
  });
}

export function useUpdateRetainer(orgId: string, retainerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: RetainerPatchBody) => {
      const { data } = await api.PATCH("/api/v1/orgs/{org_id}/retainers/{retainer_id}", { ...path(orgId, retainerId), body });
      if (!data) throw new Error("empty retainer response");
      return data;
    },
    onSuccess: () => refresh(qc, orgId),
  });
}

export function useDeleteRetainer(orgId: string, retainerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.DELETE("/api/v1/orgs/{org_id}/retainers/{retainer_id}", path(orgId, retainerId));
    },
    onSuccess: () => {
      qc.removeQueries({ queryKey: retainerKeys.detail(orgId, retainerId) });
      return refresh(qc, orgId);
    },
  });
}

export function usePauseRetainer(orgId: string, retainerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.POST("/api/v1/orgs/{org_id}/retainers/{retainer_id}/pause", path(orgId, retainerId));
    },
    onSuccess: () => refresh(qc, orgId),
  });
}

export function useResumeRetainer(orgId: string, retainerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.POST("/api/v1/orgs/{org_id}/retainers/{retainer_id}/resume", path(orgId, retainerId));
    },
    onSuccess: () => refresh(qc, orgId),
  });
}

export function useEndRetainer(orgId: string, retainerId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.POST("/api/v1/orgs/{org_id}/retainers/{retainer_id}/end", path(orgId, retainerId));
    },
    onSuccess: () => refresh(qc, orgId),
  });
}

/** For the missed list, where one component acts on rows of many retainers. */
export function usePeriodActions(orgId: string) {
  const qc = useQueryClient();
  const ids = (retainerId: string, period: string) => ({
    params: { path: { org_id: orgId, retainer_id: retainerId, period_start: period } },
  });
  const onSuccess = () => refresh(qc, orgId);
  return {
    bill: useMutation({
      mutationFn: async (v: { retainerId: string; period: string }) => {
        await api.POST("/api/v1/orgs/{org_id}/retainers/{retainer_id}/periods/{period_start}/bill", ids(v.retainerId, v.period));
      },
      onSuccess,
    }),
    skip: useMutation({
      mutationFn: async (v: { retainerId: string; period: string }) => {
        await api.POST("/api/v1/orgs/{org_id}/retainers/{retainer_id}/periods/{period_start}/skip", ids(v.retainerId, v.period));
      },
      onSuccess,
    }),
    reopen: useMutation({
      mutationFn: async (v: { retainerId: string; period: string }) => {
        await api.DELETE("/api/v1/orgs/{org_id}/retainers/{retainer_id}/periods/{period_start}", ids(v.retainerId, v.period));
      },
      onSuccess,
    }),
  };
}
