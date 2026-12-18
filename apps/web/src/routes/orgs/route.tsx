import { createFileRoute, Outlet, redirect } from "@tanstack/react-router";

import { bootstrapAuth } from "@/lib/session";

// Guard for everything under /orgs: no token after the refresh attempt means sign in first.
export const Route = createFileRoute("/orgs")({
  beforeLoad: async ({ context, location }) => {
    await bootstrapAuth();
    if (!context.auth.getToken()) {
      throw redirect({ to: "/login", search: { redirect: location.href } });
    }
  },
  component: Outlet,
});
