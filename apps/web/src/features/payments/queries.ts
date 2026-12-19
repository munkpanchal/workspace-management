import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { clientKeys } from "@/features/clients/queries";
import { invoicesQuery } from "@/features/invoices/queries";
import { api } from "@/lib/api";

import type { PaymentSearch } from "./schemas";

export const paymentKeys = {
  all: (orgId: string) => ["org", orgId, "payments"] as const,
  lists: (orgId: string) => [...paymentKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: PaymentSearch & { limit: number }) =>
    [...paymentKeys.lists(orgId), filters] as const,
  detail: (orgId: string, id: string) => [...paymentKeys.all(orgId), "detail", id] as const,
};

export const paymentsQuery = (orgId: string, filters: PaymentSearch, limit = 25) =>
  queryOptions({
    queryKey: paymentKeys.list(orgId, { ...filters, limit }),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/payments", {
        params: { path: { org_id: orgId }, query: { ...filters, limit } },
      });
      if (!data) throw new Error("empty payments response");
      return data;
    },
    placeholderData: keepPreviousData,
  });

export const paymentQuery = (orgId: string, paymentId: string) =>
  queryOptions({
    queryKey: paymentKeys.detail(orgId, paymentId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/payments/{payment_id}", {
        params: { path: { org_id: orgId, payment_id: paymentId } },
      });
      if (!data) throw new Error("empty payment response");
      return data;
    },
  });

// Under the client's detail key, so anything that refreshes the client also refreshes its balances.
export const clientSummaryQuery = (orgId: string, clientId: string) =>
  queryOptions({
    queryKey: [...clientKeys.detail(orgId, clientId), "summary"] as const,
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/clients/{client_id}/summary", {
        params: { path: { org_id: orgId, client_id: clientId } },
      });
      if (!data) throw new Error("empty summary response");
      return data;
    },
  });

/** Issued invoices of one client. Callers keep the ones with something outstanding. */
export const openInvoicesQuery = (orgId: string, clientId: string) =>
  invoicesQuery(orgId, { status: "issued", client_id: clientId }, 100);
