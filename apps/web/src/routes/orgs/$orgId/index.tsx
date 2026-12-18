import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { ROLE_LABELS } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/")({
  component: function OrgHome() {
    const { membership } = Route.useRouteContext();
    return (
      <PageHeader
        title={membership.org_name}
        description={`You are signed in as ${ROLE_LABELS[membership.role]}. Clients, projects and invoices arrive in the next phases.`}
      />
    );
  },
});
