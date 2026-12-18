import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";

import { AuthCard } from "@/features/auth/components/AuthCard";
import { AcceptInviteForm } from "@/features/auth/components/AcceptInviteForm";

export const Route = createFileRoute("/accept-invite")({
  validateSearch: z.object({ token: z.string().catch("") }),
  component: function AcceptInvite() {
    const { token } = Route.useSearch();
    return (
      <AuthCard title="Join an organization" description="You were invited to join a team.">
        {token ? (
          <AcceptInviteForm token={token} />
        ) : (
          <p role="alert" className="text-sm text-destructive">
            This invitation link is incomplete. Ask for a new one.
          </p>
        )}
      </AuthCard>
    );
  },
});
