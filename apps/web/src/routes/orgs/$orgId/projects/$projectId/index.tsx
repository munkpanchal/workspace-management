import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";

import { ProjectDetail } from "@/features/projects/components/ProjectDetail";
import { costsQuery, projectQuery } from "@/features/projects/queries";
import { can } from "@/lib/permissions";

const search = z.object({ tab: z.enum(["overview", "costs"]).default("overview").catch("overview") });

export const Route = createFileRoute("/orgs/$orgId/projects/$projectId/")({
  validateSearch: search,
  loader: async ({ context, params }) => {
    const { queryClient } = context;
    const jobs: Promise<unknown>[] = [queryClient.query(projectQuery(params.orgId, params.projectId))];
    // Roles without cost:read never request costs; the API would answer 403.
    if (can(context.membership.role, "cost:read")) {
      jobs.push(queryClient.query(costsQuery(params.orgId, params.projectId, { page: 1, limit: 25 })));
    }
    await Promise.all(jobs);
  },
  component: function ProjectDetailRoute() {
    const { orgId, projectId } = Route.useParams();
    const { tab } = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    const { data: project } = useSuspenseQuery(projectQuery(orgId, projectId));
    return (
      <ProjectDetail
        orgId={orgId}
        project={project}
        role={membership.role}
        tab={tab}
        onTabChange={(next) => {
          void navigate({ search: { tab: next }, replace: true });
        }}
        onDeleted={() => {
          void navigate({ to: "/orgs/$orgId/projects", params: { orgId } });
        }}
      />
    );
  },
});
