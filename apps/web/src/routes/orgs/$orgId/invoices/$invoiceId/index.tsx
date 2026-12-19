import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute } from "@tanstack/react-router";

import { clientQuery } from "@/features/clients/queries";
import { InvoiceDetail } from "@/features/invoices/components/InvoiceDetail";
import { invoiceQuery } from "@/features/invoices/queries";

export const Route = createFileRoute("/orgs/$orgId/invoices/$invoiceId/")({
  loader: async ({ context, params }) => {
    const invoice = await context.queryClient.query(invoiceQuery(params.orgId, params.invoiceId));
    await context.queryClient.query(clientQuery(params.orgId, invoice.client_id));
  },
  component: function InvoiceDetailRoute() {
    const { orgId, invoiceId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    const { data: invoice } = useSuspenseQuery(invoiceQuery(orgId, invoiceId));
    const { data: client } = useSuspenseQuery(clientQuery(orgId, invoice.client_id));
    return (
      <InvoiceDetail
        orgId={orgId}
        invoice={invoice}
        role={membership.role}
        clientEmail={client.email ?? ""}
        onDeleted={() => {
          void navigate({ to: "/orgs/$orgId/invoices", params: { orgId } });
        }}
      />
    );
  },
});
