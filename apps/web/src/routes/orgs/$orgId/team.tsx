import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { InviteDialog } from "@/features/team/components/InviteDialog";
import { MembersTable } from "@/features/team/components/MembersTable";
import { membersQuery } from "@/features/team/queries";
import { teamSearchSchema } from "@/features/team/schemas";

export const Route = createFileRoute("/orgs/$orgId/team")({
  validateSearch: teamSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) => context.queryClient.query(membersQuery(params.orgId, deps)),
  component: function Team() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { me, membership } = Route.useRouteContext();
    const role = membership.role;
    return (
      <>
        <PageHeader
          title="Team"
          description="People with access to this organization."
          actions={<InviteDialog orgId={orgId} canInviteOwner={role === "owner"} />}
        />
        <MembersTable
          orgId={orgId}
          filters={search}
          myUserId={me.user.id}
          myRole={role}
          onPageChange={(page) => {
            void navigate({ search: (prev) => ({ ...prev, page }) });
          }}
        />
      </>
    );
  },
});
