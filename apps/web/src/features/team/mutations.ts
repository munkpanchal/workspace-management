import { useMutation, useQueryClient } from "@tanstack/react-query";

import { api } from "@/lib/api";

import type { InviteValues } from "./schemas";
import { teamKeys } from "./queries";

export function useInviteMember(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (body: InviteValues) => {
      const { data } = await api.POST("/api/v1/orgs/{org_id}/invitations", {
        params: { path: { org_id: orgId } },
        body,
      });
      if (!data) throw new Error("empty invitation response");
      return data;
    },
    // Returned so the button stays pending until the list is fresh.
    onSuccess: () => queryClient.invalidateQueries({ queryKey: teamKeys.all(orgId) }),
  });
}

export function useUpdateMember(orgId: string) {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: async (vars: { memberId: string; role?: InviteValues["role"]; status?: "active" | "suspended" }) => {
      const { memberId, ...body } = vars;
      const { data } = await api.PATCH("/api/v1/orgs/{org_id}/members/{member_id}", {
        params: { path: { org_id: orgId, member_id: memberId } },
        body,
      });
      return data;
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey: teamKeys.all(orgId) }),
  });
}
