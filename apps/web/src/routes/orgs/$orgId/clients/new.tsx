import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { ClientForm } from "@/features/clients/components/ClientForm";
import { useCreateClient } from "@/features/clients/mutations";
import { clientToForm } from "@/features/clients/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/clients/new")({
  // UX only: the API rejects the request regardless.
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "client:write")) throw redirect({ to: "/orgs/$orgId/clients", params });
  },
  component: function NewClient() {
    const { orgId } = Route.useParams();
    const navigate = Route.useNavigate();
    const create = useCreateClient(orgId);
    return (
      <>
        <PageHeader title="Add client" />
        <ClientForm
          defaultValues={clientToForm()}
          submitLabel="Add client"
          onSubmit={async (body) => {
            const client = await create.mutateAsync(body);
            await navigate({ to: "/orgs/$orgId/clients/$clientId", params: { orgId, clientId: client.id } });
          }}
          onCancel={() => {
            void navigate({ to: "/orgs/$orgId/clients", params: { orgId } });
          }}
        />
      </>
    );
  },
});
