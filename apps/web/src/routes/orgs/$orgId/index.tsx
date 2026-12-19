import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { Widget } from "@/components/Widget";
import { MarginWidget, MrrWidget, OverdueWidget, RevenueWidget } from "@/features/dashboard/widgets";
import { MissedPanel } from "@/features/retainers/components/MissedPanel";
import { can } from "@/lib/permissions";

// No loader: every widget loads under its own Suspense and error boundary, so the page shell
// paints at once and a failing report only affects its own box.
export const Route = createFileRoute("/orgs/$orgId/")({
  component: function Dashboard() {
    const { orgId } = Route.useParams();
    const { membership } = Route.useRouteContext();
    const role = membership.role;
    const reports = can(role, "report:read");
    return (
      <>
        <PageHeader title={membership.org_name} description="Where the money stands today." />
        <Widget title="Retainer months to review" className="mb-6 border-0 p-0">
          <MissedPanel orgId={orgId} canWrite={can(role, "retainer:write")} />
        </Widget>
        {reports ? (
          <div className="grid gap-4 md:grid-cols-2">
            <Widget title="Overdue invoices"><OverdueWidget orgId={orgId} /></Widget>
            <Widget title="Retainer MRR"><MrrWidget orgId={orgId} /></Widget>
            <Widget title="Revenue"><RevenueWidget orgId={orgId} /></Widget>
            {can(role, "margin:read") ? <Widget title="Project margin"><MarginWidget orgId={orgId} /></Widget> : null}
          </div>
        ) : null}
      </>
    );
  },
});
