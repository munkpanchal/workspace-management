import { useMutation } from "@tanstack/react-query";

import { api } from "@/lib/api";
import { authStore } from "@/lib/auth-store";
import { leaveOrgs } from "@/lib/org-session";
import { queryClient } from "@/lib/query-client";

import type { AcceptInviteValues, LoginValues, SignupValues } from "./schemas";

// A new sign-in always starts from an empty cache: nothing of the previous user may linger.
function startSession(token: string): void {
  leaveOrgs(queryClient);
  authStore.setToken(token);
}

export function useLogin() {
  return useMutation({
    mutationFn: async (body: LoginValues) => {
      const { data } = await api.POST("/api/v1/auth/login", { body });
      if (data) startSession(data.access_token);
    },
  });
}

export function useSignup() {
  return useMutation({
    mutationFn: async (body: SignupValues) => {
      const { data } = await api.POST("/api/v1/auth/signup", { body });
      if (data) startSession(data.access_token);
    },
  });
}

export function useAcceptInvite(token: string) {
  return useMutation({
    mutationFn: async (values: AcceptInviteValues) => {
      const { data } = await api.POST("/api/v1/auth/accept-invite", {
        body: { token, password: values.password, full_name: values.full_name || null },
      });
      if (data) startSession(data.access_token);
    },
  });
}

export async function logout(): Promise<void> {
  try {
    await api.POST("/api/v1/auth/logout", { params: { header: { "x-requested-with": "fetch" } } });
  } finally {
    // Even if the call failed the user asked to leave: drop everything locally.
    authStore.setToken(null);
    leaveOrgs(queryClient);
  }
}
