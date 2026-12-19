import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { RetainerForm } from "@/features/retainers/components/RetainerForm";
import { useCreateRetainer } from "@/features/retainers/mutations";
import { emptyRetainer, toCreateBody } from "@/features/retainers/schemas";
import { settingsQuery } from "@/features/settings/queries";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/retainers/new")({
  validateSearch: z.object({ client: z.uuid().optional().catch(undefined) }),
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "retainer:write")) throw redirect({ to: "/orgs/$orgId/retainers", params });
  },
  loader: ({ context, params }) =>
    Promise.all([
      context.queryClient.query(clientsQuery(params.orgId, { page: 1, limit: 100, sort: "name", status: "active" })),
      context.queryClient.query(settingsQuery(params.orgId)),
    ]),
  component: function NewRetainer() {
    const { orgId } = Route.useParams();
    const { client } = Route.useSearch();
    const navigate = Route.useNavigate();
    const { data: settings } = useSuspenseQuery(settingsQuery(orgId));
    const create = useCreateRetainer(orgId);
    const back = () => navigate({ to: "/orgs/$orgId/retainers", params: { orgId } });
    return (
      <>
        <PageHeader title="New retainer" description="Invoices are drafted on the billing day of each month." />
        <RetainerForm
          orgId={orgId}
          defaultValues={emptyRetainer(client ?? "", settings.default_gst_rate_bps, settings.default_sac)}
          clientLocked={false}
          startLocked={false}
          submitLabel="Create retainer"
          onSubmit={async (values) => {
            const made = await create.mutateAsync(toCreateBody(values));
            await navigate({ to: "/orgs/$orgId/retainers/$retainerId", params: { orgId, retainerId: made.id } });
          }}
          onCancel={() => { void back(); }}
        />
      </>
    );
  },
});
