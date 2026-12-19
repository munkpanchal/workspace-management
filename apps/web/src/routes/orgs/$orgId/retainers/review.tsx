import { createFileRoute, redirect } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { invoicesQuery } from "@/features/invoices/queries";
import { ReviewInbox, reviewFilters } from "@/features/retainers/components/ReviewInbox";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/retainers/review")({
  beforeLoad: ({ context, params }) => {
    if (!can(context.membership.role, "retainer:write")) throw redirect({ to: "/orgs/$orgId/retainers", params });
  },
  loader: ({ context, params }) => context.queryClient.query(invoicesQuery(params.orgId, reviewFilters, 100)),
  component: function Review() {
    const { orgId } = Route.useParams();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader title="Review drafts" description="Invoices drafted by retainers, waiting for you to check and issue." />
        <ReviewInbox orgId={orgId} canIssue={can(membership.role, "invoice:issue")} />
      </>
    );
  },
});
