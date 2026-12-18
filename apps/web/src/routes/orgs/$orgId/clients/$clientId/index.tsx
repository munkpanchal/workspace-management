import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";

import { ClientHub } from "@/features/clients/components/ClientHub";
import { clientQuery, contactsQuery } from "@/features/clients/queries";
import { projectsQuery } from "@/features/projects/queries";

const search = z.object({ tab: z.enum(["overview", "contacts", "projects"]).default("overview").catch("overview") });

export const Route = createFileRoute("/orgs/$orgId/clients/$clientId/")({
  validateSearch: search,
  loader: async ({ context, params }) => {
    const { queryClient } = context;
    // Contacts and projects load with the client, so switching tabs never shows a spinner.
    await Promise.all([
      queryClient.query(clientQuery(params.orgId, params.clientId)),
      queryClient.query(contactsQuery(params.orgId, params.clientId)),
      queryClient.query(projectsQuery(params.orgId, { page: 1, limit: 100, sort: "code", client_id: params.clientId })),
    ]);
  },
  component: function ClientDetail() {
    const { orgId, clientId } = Route.useParams();
    const { tab } = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    const { data: client } = useSuspenseQuery(clientQuery(orgId, clientId));
    return (
      <ClientHub
        orgId={orgId}
        client={client}
        role={membership.role}
        tab={tab}
        onTabChange={(next) => {
          void navigate({ search: { tab: next }, replace: true });
        }}
        onDeleted={() => {
          void navigate({ to: "/orgs/$orgId/clients", params: { orgId } });
        }}
      />
    );
  },
});
