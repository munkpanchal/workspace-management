import { createFileRoute } from "@tanstack/react-router";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { PaymentForm } from "@/features/payments/components/PaymentForm";

export const Route = createFileRoute("/orgs/$orgId/payments/new")({
  validateSearch: z.object({ client_id: z.uuid().optional().catch(undefined) }),
  loader: ({ context, params }) =>
    context.queryClient.query(clientsQuery(params.orgId, { page: 1, limit: 100, sort: "name", status: "active" })),
  component: function NewPayment() {
    const { orgId } = Route.useParams();
    const { client_id } = Route.useSearch();
    const navigate = Route.useNavigate();
    return (
      <>
        <PageHeader title="Record payment" description="Cash that arrived, optionally applied to invoices with TDS." />
        <PaymentForm
          orgId={orgId}
          initialClientId={client_id}
          onCreated={(paymentId) => {
            void navigate({ to: "/orgs/$orgId/payments/$paymentId", params: { orgId, paymentId } });
          }}
        />
      </>
    );
  },
});
