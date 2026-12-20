import { useMutation, useQueryClient } from "@tanstack/react-query";

import { authKeys } from "@/features/auth/queries";
import { api } from "@/lib/api";

import { settingsKeys } from "./queries";
import type { SettingsBody } from "./schemas";

export function useUpdateSettings(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (body: SettingsBody) => {
      const { data } = await api.PUT("/api/v1/orgs/{org_id}/settings", { params: { path: { org_id: orgId } }, body });
      if (!data) throw new Error("empty settings response");
      return data;
    },
    onSuccess: (settings) => {
      qc.setQueryData(settingsKeys.all(orgId), settings);
      // The organization name also lives in /me (header and org picker).
      return qc.invalidateQueries({ queryKey: authKeys.me });
    },
  });
}

export const LOGO_TYPES = ["image/png", "image/jpeg"] as const;
export const LOGO_MAX_BYTES = 512 * 1024;

export function useUploadLogo(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async (file: File) => {
      // The image is the raw request body, so it needs its own content type and no JSON encoding.
      const { data } = await api.PUT("/api/v1/orgs/{org_id}/settings/logo", {
        params: { path: { org_id: orgId } },
        body: (await file.arrayBuffer()) as unknown as string,
        bodySerializer: (body) => body as unknown as BodyInit,
        headers: { "Content-Type": file.type },
      });
      if (!data) throw new Error("empty logo response");
      return data;
    },
    onSuccess: (settings) => qc.setQueryData(settingsKeys.all(orgId), settings),
  });
}

export function useDeleteLogo(orgId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async () => {
      const { data } = await api.DELETE("/api/v1/orgs/{org_id}/settings/logo", { params: { path: { org_id: orgId } } });
      if (!data) throw new Error("empty logo response");
      return data;
    },
    onSuccess: (settings) => qc.setQueryData(settingsKeys.all(orgId), settings),
  });
}

/** Renders a sample invoice from the (possibly unsaved) form values and returns the PDF blob. */
export function usePreviewInvoice(orgId: string) {
  return useMutation({
    mutationFn: async (body: SettingsBody) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/settings/invoice-preview", {
        params: { path: { org_id: orgId } },
        body,
        parseAs: "blob",
      });
      if (!(data instanceof Blob)) throw new Error("empty preview response");
      return data;
    },
  });
}
