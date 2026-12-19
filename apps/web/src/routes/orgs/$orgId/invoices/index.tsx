import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { InvoicesTable } from "@/features/invoices/components/InvoicesTable";
import { invoicesQuery } from "@/features/invoices/queries";
import { invoiceSearchSchema } from "@/features/invoices/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/invoices/")({
  validateSearch: invoiceSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) => context.queryClient.query(invoicesQuery(params.orgId, deps)),
  component: function Invoices() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader
          title="Invoices"
          description="Drafts, issued and voided invoices."
          actions={
            can(membership.role, "invoice:write") ? (
              <Button asChild><Link to="/orgs/$orgId/invoices/new" params={{ orgId }}>New invoice</Link></Button>
            ) : undefined
          }
        />
        <InvoicesTable
          orgId={orgId}
          role={membership.role}
          search={search}
          onSearchChange={(patch) => {
            void navigate({ search: (prev) => ({ ...prev, ...patch }) });
          }}
        />
      </>
    );
  },
});
