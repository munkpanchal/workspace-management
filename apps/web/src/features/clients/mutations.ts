import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

import { clientKeys } from "./queries";
import type { ClientBody, ContactFormValues } from "./schemas";

const nullIfBlank = (v: string): string | null => (v === "" ? null : v);

export function useCreateClient(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ClientBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/clients", { params: { path: { org_id: orgId } }, body });
      if (!data) throw new Error("empty client response");
      return data;
    },
    onSuccess: (client) => {
      qc.setQueryData(clientKeys.detail(orgId, client.id), client);
      return qc.invalidateQueries({ queryKey: clientKeys.lists(orgId) });
    },
  });
}

export function useUpdateClient(orgId: string, clientId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: ClientBody) => {
      const { data } = await api.PATCH("/api/v1/orgs/{org_id}/clients/{client_id}", {
        params: { path: { org_id: orgId, client_id: clientId } },
        body,
      });
      if (!data) throw new Error("empty client response");
      return data;
    },
    onSuccess: (client) => {
      qc.setQueryData(clientKeys.detail(orgId, clientId), client);
      return qc.invalidateQueries({ queryKey: clientKeys.lists(orgId) });
    },
  });
}

// Archiving is a low-risk toggle, so it updates the screen first and rolls back on failure.
export function useArchiveClient(orgId: string, clientId: string) {
  const qc = useQueryClient();
  const key = clientKeys.detail(orgId, clientId);
  return useMutation({
    mutationFn: async (archive: boolean) => {
      const path = archive ? "/api/v1/orgs/{org_id}/clients/{client_id}/archive" : "/api/v1/orgs/{org_id}/clients/{client_id}/unarchive";
      const { data } = await api.POST(path, { params: { path: { org_id: orgId, client_id: clientId } } });
      if (!data) throw new Error("empty client response");
      return data;
    },
    onMutate: async (archive) => {
      await qc.cancelQueries({ queryKey: key });
      const previous = qc.getQueryData(key);
      if (previous) qc.setQueryData(key, { ...previous, status: archive ? "archived" : "active" });
      return { previous };
    },
    onError: (_error, _vars, ctx) => {
      if (ctx?.previous) qc.setQueryData(key, ctx.previous);
    },
    onSettled: () => qc.invalidateQueries({ queryKey: clientKeys.all(orgId) }),
  });
}

export function useDeleteClient(orgId: string, clientId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      await api.DELETE("/api/v1/orgs/{org_id}/clients/{client_id}", {
        params: { path: { org_id: orgId, client_id: clientId } },
      });
    },
    onSuccess: () => {
      qc.removeQueries({ queryKey: clientKeys.detail(orgId, clientId) });
      return qc.invalidateQueries({ queryKey: clientKeys.lists(orgId) });
    },
  });
}

export function useSaveContact(orgId: string, clientId: string, contactId: string | null) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (v: ContactFormValues) => {
      const body = { name: v.name, email: nullIfBlank(v.email), phone: nullIfBlank(v.phone), is_primary: v.is_primary };
      const path = { org_id: orgId, client_id: clientId };
      if (contactId) {
        await api.PATCH("/api/v1/orgs/{org_id}/clients/{client_id}/contacts/{contact_id}", {
          params: { path: { ...path, contact_id: contactId } },
          body,
        });
      } else {
        await api.POST("/api/v1/orgs/{org_id}/clients/{client_id}/contacts", { params: { path }, body });
      }
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: clientKeys.contacts(orgId, clientId) }),
  });
}

export function useDeleteContact(orgId: string, clientId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (contactId: string) => {
      await api.DELETE("/api/v1/orgs/{org_id}/clients/{client_id}/contacts/{contact_id}", {
        params: { path: { org_id: orgId, client_id: clientId, contact_id: contactId } },
      });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: clientKeys.contacts(orgId, clientId) }),
  });
}
