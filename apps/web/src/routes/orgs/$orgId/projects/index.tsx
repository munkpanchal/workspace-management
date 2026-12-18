import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { ProjectsTable } from "@/features/projects/components/ProjectsTable";
import { projectsQuery } from "@/features/projects/queries";
import { projectSearchSchema } from "@/features/projects/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/projects/")({
  validateSearch: projectSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) => context.queryClient.query(projectsQuery(params.orgId, deps)),
  component: function Projects() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader
          title="Projects"
          description="Fixed-fee projects and retainers across all clients."
          actions={
            can(membership.role, "project:write") ? (
              <Button asChild>
                <Link to="/orgs/$orgId/projects/new" params={{ orgId }}>Add project</Link>
              </Button>
            ) : undefined
          }
        />
        <ProjectsTable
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
