import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { RetainerDetail } from "@/features/retainers/components/RetainerDetail";
import { periodsQuery, retainerQuery } from "@/features/retainers/queries";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/retainers/$retainerId/")({
  loader: ({ context, params }) =>
    Promise.all([
      context.queryClient.query(retainerQuery(params.orgId, params.retainerId)),
      context.queryClient.query(periodsQuery(params.orgId, params.retainerId)),
    ]),
  component: function RetainerRoute() {
    const { orgId, retainerId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    const { data } = useSuspenseQuery(retainerQuery(orgId, retainerId));
    return (
      <RetainerDetail
        orgId={orgId}
        retainer={data}
        canWrite={can(membership.role, "retainer:write")}
        onDeleted={() => { void navigate({ to: "/orgs/$orgId/retainers", params: { orgId } }); }}
      />
    );
  },
});
