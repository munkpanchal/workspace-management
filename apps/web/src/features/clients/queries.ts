import { keepPreviousData, queryOptions } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { ClientSearch } from "./schemas";

export const clientKeys = {
  all: (orgId: string) => ["org", orgId, "clients"] as const,
  lists: (orgId: string) => [...clientKeys.all(orgId), "list"] as const,
  list: (orgId: string, filters: ClientSearch) => [...clientKeys.lists(orgId), filters] as const,
  details: (orgId: string) => [...clientKeys.all(orgId), "detail"] as const,
  detail: (orgId: string, id: string) => [...clientKeys.details(orgId), id] as const,
  // Under detail, so invalidating a client's detail also refreshes its contacts.
  contacts: (orgId: string, id: string) => [...clientKeys.detail(orgId, id), "contacts"] as const,
};

export const clientsQuery = (orgId: string, filters: ClientSearch) =>
  queryOptions({
    queryKey: clientKeys.list(orgId, filters),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/clients", {
        params: { path: { org_id: orgId }, query: filters },
      });
      if (!data) throw new Error("empty clients response");
      return data;
    },
    placeholderData: keepPreviousData,
  });

export const clientQuery = (orgId: string, clientId: string) =>
  queryOptions({
    queryKey: clientKeys.detail(orgId, clientId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/clients/{client_id}", {
        params: { path: { org_id: orgId, client_id: clientId } },
      });
      if (!data) throw new Error("empty client response");
      return data;
    },
  });

export const contactsQuery = (orgId: string, clientId: string) =>
  queryOptions({
    queryKey: clientKeys.contacts(orgId, clientId),
    queryFn: async () => {
      const { data } = await api.GET("/api/v1/orgs/{org_id}/clients/{client_id}/contacts", {
        params: { path: { org_id: orgId, client_id: clientId } },
      });
      if (!data) throw new Error("empty contacts response");
      return data;
    },
  });
