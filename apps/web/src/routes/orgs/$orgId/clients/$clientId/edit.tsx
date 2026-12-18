import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { ClientForm } from "@/features/clients/components/ClientForm";
import { useUpdateClient } from "@/features/clients/mutations";
import { clientQuery } from "@/features/clients/queries";
import { clientToForm } from "@/features/clients/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/clients/$clientId/edit")({
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "client:write")) throw redirect({ to: "/orgs/$orgId/clients/$clientId", params });
  },
  loader: ({ context, params }) => context.queryClient.query(clientQuery(params.orgId, params.clientId)),
  component: function EditClient() {
    const { orgId, clientId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { data: client } = useSuspenseQuery(clientQuery(orgId, clientId));
    const update = useUpdateClient(orgId, clientId);
    const back = () => navigate({ to: "/orgs/$orgId/clients/$clientId", params: { orgId, clientId } });
    return (
      <>
        <PageHeader title={`Edit ${client.name}`} />
        <ClientForm
          defaultValues={clientToForm(client)}
          submitLabel="Save changes"
          onSubmit={async (body) => {
            await update.mutateAsync(body);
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
