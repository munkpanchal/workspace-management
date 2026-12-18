import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { ProjectForm } from "@/features/projects/components/ProjectForm";
import { useUpdateProject } from "@/features/projects/mutations";
import { projectQuery } from "@/features/projects/queries";
import { projectToForm } from "@/features/projects/schemas";
import { can } from "@/lib/permissions";

const PICKER = { page: 1, limit: 100, sort: "name", status: "active" } as const;

export const Route = createFileRoute("/orgs/$orgId/projects/$projectId/edit")({
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "project:write")) throw redirect({ to: "/orgs/$orgId/projects/$projectId", params });
  },
  loader: async ({ context, params }) => {
    await Promise.all([
      context.queryClient.query(projectQuery(params.orgId, params.projectId)),
      context.queryClient.query(clientsQuery(params.orgId, PICKER)),
    ]);
  },
  component: function EditProject() {
    const { orgId, projectId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { data: project } = useSuspenseQuery(projectQuery(orgId, projectId));
    const update = useUpdateProject(orgId, projectId);
    const back = () => navigate({ to: "/orgs/$orgId/projects/$projectId", params: { orgId, projectId } });
    return (
      <>
        <PageHeader title={`Edit ${project.name}`} />
        <ProjectForm
          orgId={orgId}
          defaultValues={projectToForm(project)}
          codeLocked
          submitLabel="Save changes"
          onSubmit={async (body) => {
            // The client and code are fixed after creation, so they are not sent.
            await update.mutateAsync({
              name: body.name,
              billing_type: body.billing_type,
              status: body.status,
              budget_paise: body.budget_paise,
              start_date: body.start_date,
              end_date: body.end_date,
            });
            await back();
          }}
          onCancel={() => {
            void back();
          }}
        />
      </>
    );
  },
});
