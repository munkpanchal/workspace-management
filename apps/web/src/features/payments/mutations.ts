import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { auditKeys } from "@/features/audit/queries";
import { clientKeys } from "@/features/clients/queries";
import { invoiceKeys } from "@/features/invoices/queries";
import { reportKeys } from "@/features/reports/queries";
import { api } from "@/lib/api";

import { paymentKeys } from "./queries";
import type { AllocationBody, CreditNoteBody, PaymentCreateBody } from "./schemas";

// Money moves are never optimistic. One payment touches the payment lists, the invoices it settles
// (balances and status), the client's summary and the receivables report, so all of them refresh,
// and the returned promise keeps the button pending until the fresh numbers are in.
function refreshReceivables(qc: QueryClient, orgId: string) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: paymentKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: invoiceKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: clientKeys.details(orgId) }),
    qc.invalidateQueries({ queryKey: reportKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: auditKeys.all(orgId) }),
  ]);
}

/**
 * `key` identifies one user intent. Reuse it when retrying the same form so a lost response cannot
 * record the payment twice; the form makes a new one after a success.
 */
export function useCreatePayment(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ body, key }: { body: PaymentCreateBody; key: string }) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/payments", {
        params: { path: { org_id: orgId }, header: { "Idempotency-Key": key } },
        body,
      });
      if (!data) throw new Error("empty payment response");
      return data;
    },
    onSuccess: () => refreshReceivables(qc, orgId),
  });
}

export function useAddAllocation(orgId: string, paymentId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: AllocationBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/payments/{payment_id}/allocations", {
        params: { path: { org_id: orgId, payment_id: paymentId } },
        body,
      });
      if (!data) throw new Error("empty payment response");
      return data;
    },
    onSuccess: () => refreshReceivables(qc, orgId),
  });
}

export function useDeleteAllocation(orgId: string, paymentId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (allocationId: string) => {
      await api.DELETE("/api/v1/orgs/{org_id}/payments/{payment_id}/allocations/{allocation_id}", {
        params: { path: { org_id: orgId, payment_id: paymentId, allocation_id: allocationId } },
      });
    },
    onSuccess: () => refreshReceivables(qc, orgId),
  });
}

export function useDeletePayment(orgId: string, paymentId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.DELETE("/api/v1/orgs/{org_id}/payments/{payment_id}", {
        params: { path: { org_id: orgId, payment_id: paymentId } },
      });
    },
    onSuccess: () => {
      qc.removeQueries({ queryKey: paymentKeys.detail(orgId, paymentId) });
      return refreshReceivables(qc, orgId);
    },
  });
}

export function useCreateCreditNote(orgId: string, invoiceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: CreditNoteBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/invoices/{invoice_id}/credit-notes", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
        body,
      });
      if (!data) throw new Error("empty credit note response");
      return data;
    },
    onSuccess: () => refreshReceivables(qc, orgId),
  });
}
