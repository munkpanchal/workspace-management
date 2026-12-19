import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { InvoiceEditor } from "@/features/invoices/components/InvoiceEditor";
import { useUpdateInvoice } from "@/features/invoices/mutations";
import { invoiceQuery } from "@/features/invoices/queries";
import { invoiceToForm, toPatchBody } from "@/features/invoices/schemas";
import { settingsQuery } from "@/features/settings/queries";
import { can } from "@/lib/permissions";

const PICKER = { page: 1, limit: 100, sort: "name", status: "active" } as const;

export const Route = createFileRoute("/orgs/$orgId/invoices/$invoiceId/edit")({
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "invoice:write")) throw redirect({ to: "/orgs/$orgId/invoices/$invoiceId", params });
  },
  loader: async ({ context, params }) => {
    const [invoice] = await Promise.all([
      context.queryClient.query(invoiceQuery(params.orgId, params.invoiceId)),
      context.queryClient.query(clientsQuery(params.orgId, PICKER)),
      context.queryClient.query(settingsQuery(params.orgId)),
    ]);
    // Only drafts are editable; the API refuses anything else, this just avoids a dead form.
    if (invoice.status !== "draft") throw redirect({ to: "/orgs/$orgId/invoices/$invoiceId", params });
  },
  component: function EditInvoice() {
    const { orgId, invoiceId } = Route.useParams();
    const navigate = Route.useNavigate();
    const { data: invoice } = useSuspenseQuery(invoiceQuery(orgId, invoiceId));
    const { data: settings } = useSuspenseQuery(settingsQuery(orgId));
    const update = useUpdateInvoice(orgId, invoiceId);
    const back = () => navigate({ to: "/orgs/$orgId/invoices/$invoiceId", params: { orgId, invoiceId } });
    return (
      <>
        <PageHeader title="Edit draft" description={invoice.client_name} />
        <InvoiceEditor
          orgId={orgId}
          orgState={settings.state_code}
          defaults={{ rateBps: settings.default_gst_rate_bps, sac: settings.default_sac }}
          defaultValues={invoiceToForm(invoice)}
          clientLocked
          submitLabel="Save draft"
          onSubmit={async (values) => {
            await update.mutateAsync(toPatchBody(values));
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
