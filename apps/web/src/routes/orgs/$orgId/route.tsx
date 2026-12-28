import { createFileRoute, notFound } from "@tanstack/react-router";

import { AppShell } from "@/components/AppShell";
import { meQuery } from "@/features/auth/queries";
import { enterOrg } from "@/lib/org-session";

export const Route = createFileRoute("/orgs/$orgId")({
  beforeLoad: async ({ context, params }) => {
    // Drops the cache first when this is a different organization than the last one.
    enterOrg(context.queryClient, params.orgId);
    const me = await context.queryClient.query(meQuery);
    const membership = me.memberships.find(
      (m) => m.org_id === params.orgId && m.status === "active" && !m.org_suspended,
    );
    if (!membership) throw notFound();
    return { me, membership };
  },
  component: function OrgLayout() {
    const { me, membership } = Route.useRouteContext();
    return (
      <AppShell
        orgId={membership.org_id}
        orgName={membership.org_name}
        role={membership.role}
        userName={me.user.full_name}
      />
    );
  },
});
