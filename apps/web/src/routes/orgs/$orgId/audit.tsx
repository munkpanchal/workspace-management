import { createFileRoute, redirect } from "@tanstack/react-router";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { AuditFeed } from "@/features/audit/AuditFeed";
import { auditFeedQuery, ENTITY_TYPES } from "@/features/audit/queries";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/audit")({
  validateSearch: z.object({ type: z.enum(ENTITY_TYPES).optional().catch(undefined) }),
  loaderDeps: ({ search }) => search,
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "audit:read")) throw redirect({ to: "/orgs/$orgId", params });
  },
  loader: ({ context, params, deps }) => context.queryClient.infiniteQuery(auditFeedQuery(params.orgId, deps.type)),
  component: function Audit() {
    const { orgId } = Route.useParams();
    const { type } = Route.useSearch();
    const navigate = Route.useNavigate();
    return (
      <>
        <PageHeader title="Audit log" description="Who changed what, newest first. Entries cannot be edited or removed." />
        <AuditFeed orgId={orgId} entityType={type} onEntityTypeChange={(t) => { void navigate({ search: { type: t } }); }} />
      </>
    );
  },
});
