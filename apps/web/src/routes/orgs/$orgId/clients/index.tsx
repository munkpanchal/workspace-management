import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { ClientsTable } from "@/features/clients/components/ClientsTable";
import { clientsQuery } from "@/features/clients/queries";
import { clientSearchSchema } from "@/features/clients/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/clients/")({
  validateSearch: clientSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) => context.queryClient.query(clientsQuery(params.orgId, deps)),
  component: function Clients() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader
          title="Clients"
          description="The companies you work for and invoice."
          actions={
            can(membership.role, "client:write") ? (
              <Button asChild>
                <Link to="/orgs/$orgId/clients/new" params={{ orgId }}>Add client</Link>
              </Button>
            ) : undefined
          }
        />
        <ClientsTable
          orgId={orgId}
          role={membership.role}
          search={search}
          onSearchChange={(patch) => {
            void navigate({ search: (prev) => ({ ...prev, ...patch }) });
          }}
        />
      </>
    );
  },
});
