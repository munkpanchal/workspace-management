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
