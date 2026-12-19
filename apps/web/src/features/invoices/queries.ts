import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { InvoiceSearch } from "./schemas";

export const invoiceKeys = {
  all: (orgId: string) => ["org", orgId, "invoices"] as const,
  lists: (orgId: string) => [...invoiceKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: InvoiceSearch & { limit: number }) =>
    [...invoiceKeys.lists(orgId), filters] as const,
  details: (orgId: string) => [...invoiceKeys.all(orgId), "detail"] as const,
  detail: (orgId: string, id: string) => [...invoiceKeys.details(orgId), id] as const,
};

export const invoicesQuery = (orgId: string, filters: InvoiceSearch, limit = 25) =>
  queryOptions({
    queryKey: invoiceKeys.list(orgId, { ...filters, limit }),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/invoices", {
        params: { path: { org_id: orgId }, query: { ...filters, limit } },
      });
      if (!data) throw new Error("empty invoices response");
      return data;
    },
    placeholderData: keepPreviousData,
  });

export const invoiceQuery = (orgId: string, invoiceId: string) =>
  queryOptions({
    queryKey: invoiceKeys.detail(orgId, invoiceId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/invoices/{invoice_id}", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
      });
      if (!data) throw new Error("empty invoice response");
      return data;
    },
  });

// Under the invoice's detail key, so refreshing the invoice refreshes its credit notes too.
export const creditNotesQuery = (orgId: string, invoiceId: string) =>
  queryOptions({
    queryKey: [...invoiceKeys.detail(orgId, invoiceId), "credit-notes"] as const,
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/invoices/{invoice_id}/credit-notes", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
      });
      if (!data) throw new Error("empty credit notes response");
      return data;
    },
  });
