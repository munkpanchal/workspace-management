import { createFileRoute } from "@tanstack/react-router";

import { PageHeader } from "@/components/PageHeader";
import { Widget } from "@/components/Widget";
import { ExportButtons } from "@/features/exports/ExportButtons";
import { MarginTable } from "@/features/reports/components/MarginTable";
import { RetainerMrr } from "@/features/reports/components/RetainerMrr";
import { RevenueTable } from "@/features/reports/components/RevenueTable";
import { can } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/$orgId/reports")({
  component: function Reports() {
    const { orgId } = Route.useParams();
    const { membership } = Route.useRouteContext();
    return (
      <>
        <PageHeader title="Reports" description="Revenue is taxable value after credit notes. GST is never counted." />
        <div className="space-y-6">
          <Widget title="Revenue by client and month"><RevenueTable orgId={orgId} /></Widget>
          {can(membership.role, "margin:read") ? <Widget title="Project margin"><MarginTable orgId={orgId} /></Widget> : null}
          <Widget title="Retainer MRR"><RetainerMrr orgId={orgId} /></Widget>
          {can(membership.role, "export") ? <Widget title="Export"><ExportButtons orgId={orgId} /></Widget> : null}
        </div>
      </>
    );
  },
});
