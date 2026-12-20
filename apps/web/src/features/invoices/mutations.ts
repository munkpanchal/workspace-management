import { useMutation, useQueryClient, type QueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { auditKeys } from "@/features/audit/queries";
import { clientKeys } from "@/features/clients/queries";
import { reportKeys } from "@/features/reports/queries";
import { retainerKeys } from "@/features/retainers/queries";

import { invoiceKeys } from "./queries";
import type { InvoiceCreateBody, InvoicePatchBody } from "./schemas";

// Money-critical actions are never optimistic: the screen changes only after the server answers,
// and every one returns its invalidation so the button stays pending until fresh data arrives.
// Issuing and voiding also change what the client page shows, the reports (revenue, receivables,
// margin) and the audit log, so those are refreshed too.
function refreshInvoices(qc: QueryClient, orgId: string, invoiceId?: string) {
  return Promise.all([
    qc.invalidateQueries({ queryKey: invoiceKeys.lists(orgId) }),
    invoiceId ? qc.invalidateQueries({ queryKey: invoiceKeys.detail(orgId, invoiceId) }) : undefined,
    qc.invalidateQueries({ queryKey: clientKeys.details(orgId) }),
    // Voiding frees a retainer month and deleting a draft skips it.
    qc.invalidateQueries({ queryKey: retainerKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: reportKeys.all(orgId) }),
    qc.invalidateQueries({ queryKey: auditKeys.all(orgId) }),
  ]);
}

export function useCreateInvoice(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: InvoiceCreateBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/invoices", { params: { path: { org_id: orgId } }, body });
      if (!data) throw new Error("empty invoice response");
      return data;
    },
    onSuccess: (invoice) => {
      qc.setQueryData(invoiceKeys.detail(orgId, invoice.id), invoice);
      return refreshInvoices(qc, orgId);
    },
  });
}

export function useUpdateInvoice(orgId: string, invoiceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: InvoicePatchBody) => {
      const { data } = await api.PATCH("/api/v1/orgs/{org_id}/invoices/{invoice_id}", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
        body,
      });
      if (!data) throw new Error("empty invoice response");
      return data;
    },
    onSuccess: (invoice) => {
      qc.setQueryData(invoiceKeys.detail(orgId, invoiceId), invoice);
      return refreshInvoices(qc, orgId, invoiceId);
    },
  });
}

export function useDeleteInvoice(orgId: string, invoiceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.DELETE("/api/v1/orgs/{org_id}/invoices/{invoice_id}", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
      });
    },
    onSuccess: () => {
      qc.removeQueries({ queryKey: invoiceKeys.detail(orgId, invoiceId) });
      return refreshInvoices(qc, orgId);
    },
  });
}

export function useIssueInvoice(orgId: string, invoiceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/invoices/{invoice_id}/issue", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
      });
      if (!data) throw new Error("empty invoice response");
      return data;
    },
    onSuccess: (invoice) => {
      qc.setQueryData(invoiceKeys.detail(orgId, invoiceId), invoice);
      return refreshInvoices(qc, orgId, invoiceId);
    },
  });
}

export function useVoidInvoice(orgId: string, invoiceId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (reason: string) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/invoices/{invoice_id}/void", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
        body: { reason },
      });
      if (!data) throw new Error("empty invoice response");
      return data;
    },
    onSuccess: (invoice) => {
      qc.setQueryData(invoiceKeys.detail(orgId, invoiceId), invoice);
      return refreshInvoices(qc, orgId, invoiceId);
    },
  });
}

export function useSendInvoice(orgId: string, invoiceId: string) {
  return useMutation({
    mutationFn: async (vars: { to: string[]; message: string | null }) => {
      await api.POST("/api/v1/orgs/{org_id}/invoices/{invoice_id}/send", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
        body: vars,
      });
    },
  });
}

const PDF_POLL_MS = 1500;
const PDF_POLL_TRIES = 12;

/** Asks for the PDF link, waiting a few seconds for the background render when it is not ready. */
export function useDownloadPdf(orgId: string, invoiceId: string) {
  return useMutation({
    mutationFn: async () => {
      for (let attempt = 0; attempt < PDF_POLL_TRIES; attempt += 1) {
        const { data } = await api.GET("/api/v1/orgs/{org_id}/invoices/{invoice_id}/pdf", {
          params: { path: { org_id: orgId, invoice_id: invoiceId } },
        });
        if (data?.status === "ready" && data.url) return data.url;
        await new Promise((resolve) => setTimeout(resolve, PDF_POLL_MS));
      }
      throw new Error("The PDF is still being prepared. Try again in a moment.");
    },
    onSuccess: (url) => {
      // A link click, not window.open: it is allowed after an async wait and keeps this page.
      const a = document.createElement("a");
      a.href = url;
      a.rel = "noopener";
      a.click();
    },
  });
}

/** A GET, but a mutation: a fresh render each time, never cached, and it has no side effects. */
export function useDraftPreview(orgId: string, invoiceId: string) {
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/invoices/{invoice_id}/preview", {
        params: { path: { org_id: orgId, invoice_id: invoiceId } },
        parseAs: "blob",
      });
      if (!(data instanceof Blob)) throw new Error("empty preview response");
      return data;
    },
  });
}
