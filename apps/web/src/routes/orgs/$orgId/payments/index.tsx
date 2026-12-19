import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { PaymentsTable } from "@/features/payments/components/PaymentsTable";
import { paymentsQuery } from "@/features/payments/queries";
import { paymentSearchSchema } from "@/features/payments/schemas";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/payments/")({
  validateSearch: paymentSearchSchema,
  loaderDeps: ({ search }) => search,
  loader: ({ context, params, deps }) => context.queryClient.query(paymentsQuery(params.orgId, deps)),
  component: function Payments() {
    const { orgId } = Route.useParams();
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader
          title="Payments"
          description="Money received, and what it was applied to."
          actions={
            can(membership.role, "payment:write") ? (
              <Button asChild><Link to="/orgs/$orgId/payments/new" params={{ orgId }}>Record payment</Link></Button>
            ) : undefined
          }
        />
        <PaymentsTable orgId={orgId} search={search} onCursor={(cursor) => { void navigate({ search: (p) => ({ ...p, cursor }) }); }} />
      </>
    );
  },
});
