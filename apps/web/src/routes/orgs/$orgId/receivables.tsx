import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { AgingReport } from "@/features/reports/AgingReport";
import { agingQuery } from "@/features/reports/queries";

export const Route = createFileRoute("/orgs/$orgId/receivables")({
  loader: ({ context, params }) => context.queryClient.query(agingQuery(params.orgId)),
  component: function Receivables() {
    const { orgId } = Route.useParams();
    return (
      <>
        <PageHeader title="Receivables" description="What clients still owe, by how late it is." />
        <AgingReport orgId={orgId} />
      </>
    );
  },
});
