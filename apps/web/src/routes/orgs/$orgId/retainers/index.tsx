import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { MissedPanel } from "@/features/retainers/components/MissedPanel";
import { RetainersTable } from "@/features/retainers/components/RetainersTable";
import { missedQuery, retainersQuery } from "@/features/retainers/queries";
import { retainerSearchSchema } from "@/features/retainers/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/retainers/")({
  validateSearch: retainerSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) =>
    Promise.all([context.queryClient.query(retainersQuery(params.orgId, deps)), context.queryClient.query(missedQuery(params.orgId))]),
  component: function Retainers() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    const canWrite = can(membership.role, "retainer:write");
    return (
      <>
        <PageHeader
          title="Retainers"
          description="Each active retainer drafts one invoice a month."
          actions={
            canWrite ? (
              <>
                <Button variant="outline" asChild><Link to="/orgs/$orgId/retainers/review" params={{ orgId }}>Review drafts</Link></Button>
                <Button asChild><Link to="/orgs/$orgId/retainers/new" params={{ orgId }}>New retainer</Link></Button>
              </>
            ) : undefined
          }
        />
        <MissedPanel orgId={orgId} canWrite={canWrite} />
        <RetainersTable orgId={orgId} search={search} onSearchChange={(patch) => { void navigate({ search: patch }); }} />
      </>
    );
  },
});
