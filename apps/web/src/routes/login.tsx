import { createFileRoute, redirect } from "@tanstack/react-router";
import { z } from "zod";

import { AuthCard } from "@/features/auth/components/AuthCard";
import { LoginForm } from "@/features/auth/components/LoginForm";
import { safeRedirect } from "@/features/auth/schemas";
import { bootstrapAuth } from "@/lib/session";

export const Route = createFileRoute("/login")({
  validateSearch: z.object({ redirect: safeRedirect }),
  beforeLoad: async ({ context, search }) => {
    await bootstrapAuth();
    if (context.auth.getToken()) throw redirect({ to: search.redirect ?? "/orgs" });
  },
  component: function Login() {
    const { redirect: to } = Route.useSearch();
    return (
      <AuthCard title="Welcome back" description="Sign in to pick up your clients, projects and invoices.">
        <LoginForm redirect={to} />
      </AuthCard>
    );
  },
});
