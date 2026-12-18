import { createFileRoute, redirect } from "@tanstack/react-router";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { ProjectForm } from "@/features/projects/components/ProjectForm";
import { useCreateProject } from "@/features/projects/mutations";
import { projectToForm } from "@/features/projects/schemas";
import { can } from "@/lib/permissions";

const PICKER = { page: 1, limit: 100, sort: "name", status: "active" } as const;

export const Route = createFileRoute("/orgs/$orgId/projects/new")({
  // `client` pre-selects the client when arriving from a client page.
  validateSearch: z.object({ client: z.uuid().optional().catch(undefined) }),
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "project:write")) throw redirect({ to: "/orgs/$orgId/projects", params });
  },
  loader: ({ context, params }) => context.queryClient.query(clientsQuery(params.orgId, PICKER)),
  component: function NewProject() {
    const { orgId } = Route.useParams();
    const { client } = Route.useSearch();
    const navigate = Route.useNavigate();
    const create = useCreateProject(orgId);
    return (
      <>
        <PageHeader title="Add project" />
        <ProjectForm
          orgId={orgId}
          defaultValues={projectToForm(undefined, client)}
          codeLocked={false}
          submitLabel="Add project"
          onSubmit={async (body) => {
            const project = await create.mutateAsync(body);
            await navigate({ to: "/orgs/$orgId/projects/$projectId", params: { orgId, projectId: project.id } });
          }}
          onCancel={() => {
            void navigate({ to: "/orgs/$orgId/projects", params: { orgId } });
          }}
        />
      </>
    );
  },
});
