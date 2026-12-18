import { createFileRoute, redirect } from "@tanstack/react-router";

import { AuthCard } from "@/features/auth/components/AuthCard";
import { SignupForm } from "@/features/auth/components/SignupForm";
import { bootstrapAuth } from "@/lib/session";

export const Route = createFileRoute("/signup")({
  beforeLoad: async ({ context }) => {
    await bootstrapAuth();
    if (context.auth.getToken()) throw redirect({ to: "/orgs" });
  },
  component: () => (
    <AuthCard title="Create your organization" description="You become its owner. Invite your team afterwards.">
      <SignupForm />
    </AuthCard>
  ),
});
