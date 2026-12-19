import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { clientsQuery } from "@/features/clients/queries";
import { InvoiceEditor } from "@/features/invoices/components/InvoiceEditor";
import { useCreateInvoice } from "@/features/invoices/mutations";
import { toCreateBody, type InvoiceFormValues } from "@/features/invoices/schemas";
import { settingsQuery } from "@/features/settings/queries";
import { can } from "@/lib/permissions";

const PICKER = { page: 1, limit: 100, sort: "name", status: "active" } as const;

export const Route = createFileRoute("/orgs/$orgId/invoices/new")({
  // `client` pre-selects the client when arriving from a client page.
  validateSearch: z.object({ client: z.uuid().optional().catch(undefined) }),
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "invoice:write")) throw redirect({ to: "/orgs/$orgId/invoices", params });
  },
  loader: async ({ context, params }) => {
    await Promise.all([
      context.queryClient.query(clientsQuery(params.orgId, PICKER)),
      context.queryClient.query(settingsQuery(params.orgId)),
    ]);
  },
  component: function NewInvoice() {
    const { orgId } = Route.useParams();
    const { client } = Route.useSearch();
    const navigate = Route.useNavigate();
    const create = useCreateInvoice(orgId);
    const { data: settings } = useSuspenseQuery(settingsQuery(orgId));
    const { data: clients } = useSuspenseQuery(clientsQuery(orgId, PICKER));
    const chosen = clients.items.find((c) => c.id === client);
    const defaults = { rateBps: settings.default_gst_rate_bps, sac: settings.default_sac };
    const initial: InvoiceFormValues = {
      client_id: chosen?.id ?? "",
      place_of_supply_state_code: chosen?.state_code ?? "",
      issue_date: "",
      due_date: "",
      reverse_charge: false,
      notes: "",
      lines: [],
    };
    return (
      <>
        <PageHeader title="New invoice" description="Saved as a draft. It gets a number when you issue it." />
        <InvoiceEditor
          orgId={orgId}
          orgState={settings.state_code}
          defaults={defaults}
          defaultValues={initial}
          clientLocked={false}
          submitLabel="Save draft"
          onSubmit={async (values) => {
            const invoice = await create.mutateAsync(toCreateBody(values));
            await navigate({ to: "/orgs/$orgId/invoices/$invoiceId", params: { orgId, invoiceId: invoice.id } });
          }}
          onCancel={() => {
            void navigate({ to: "/orgs/$orgId/invoices", params: { orgId } });
          }}
        />
      </>
    );
  },
});
