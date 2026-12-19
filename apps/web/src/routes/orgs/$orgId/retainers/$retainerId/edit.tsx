import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { RetainerForm } from "@/features/retainers/components/RetainerForm";
import { useUpdateRetainer } from "@/features/retainers/mutations";
import { retainerQuery } from "@/features/retainers/queries";
import { retainerToForm, toPatchBody } from "@/features/retainers/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/retainers/$retainerId/edit")({
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "retainer:write")) throw redirect({ to: "/orgs/$orgId/retainers/$retainerId", params });
  },
  loader: async ({ context, params }) => {
    const [retainer] = await Promise.all([
      context.queryClient.query(retainerQuery(params.orgId, params.retainerId)),
      context.queryClient.query(clientsQuery(params.orgId, { page: 1, limit: 100, sort: "name", status: "active" })),
    ]);
    if (retainer.status === "ended") throw redirect({ to: "/orgs/$orgId/retainers/$retainerId", params });
  },
  component: function EditRetainer() {
    const { orgId, retainerId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { data: retainer } = useSuspenseQuery(retainerQuery(orgId, retainerId));
    const update = useUpdateRetainer(orgId, retainerId);
    const startLocked = retainer.periods_billed > 0;
    const back = () => navigate({ to: "/orgs/$orgId/retainers/$retainerId", params: { orgId, retainerId } });
    return (
      <>
        <PageHeader title="Edit retainer" description="Changes apply to months not yet drafted. Existing drafts keep their amount." />
        <RetainerForm
          orgId={orgId}
          defaultValues={retainerToForm(retainer)}
          clientLocked
          startLocked={startLocked}
          submitLabel="Save"
          onSubmit={async (values) => {
            await update.mutateAsync(toPatchBody(values, startLocked));
            await back();
          }}
          onCancel={() => { void back(); }}
        />
      </>
    );
  },
});
