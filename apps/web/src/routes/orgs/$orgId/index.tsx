import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { PageHeader } from "@/components/PageHeader";
import { Widget, WidgetBoundary } from "@/components/Widget";
import {
  ActiveProjectsWidget,
  AgingWidget,
  DraftsPrompt,
  MarginWidget,
  MonthRevenueStat,
  MrrStat,
  OutstandingStat,
  OverdueStat,
  OverdueWidget,
  PaymentsWidget,
  RecentInvoicesWidget,
  RevenueWidget,
  StatTile,
  TopClientsWidget,
} from "@/features/dashboard/widgets";
import { MissedPanel } from "@/features/retainers/components/MissedPanel";
import { can, type Role } from "@/lib/permissions";

const LINK = "text-primary underline-offset-4 hover:underline";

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
        <PageHeader
          title={membership.org_name}
          description={reports ? "Where the money stands today." : "Recent invoices and active projects."}
          actions={<Actions orgId={orgId} role={role} />}
        />
        {/* Both prompts render nothing when there is nothing to do, so they have no skeleton. */}
        <WidgetBoundary name="Unbilled months" fallback={null}>
          <MissedPanel orgId={orgId} canWrite={can(role, "retainer:write")} />
        </WidgetBoundary>
        {can(role, "invoice:issue") ? (
          <WidgetBoundary name="Retainer drafts" fallback={null}><DraftsPrompt orgId={orgId} /></WidgetBoundary>
        ) : null}
        {reports ? <MoneyOverview orgId={orgId} role={role} /> : <WorkOverview orgId={orgId} />}
      </>
    );
  },
});

function Actions({ orgId, role }: { orgId: string; role: Role }) {
  return (
    <>
      {can(role, "payment:write") ? (
        <Button variant="outline" asChild><Link to="/orgs/$orgId/payments/new" params={{ orgId }}>Record payment</Link></Button>
      ) : null}
      {can(role, "invoice:write") ? (
        <Button asChild><Link to="/orgs/$orgId/invoices/new" params={{ orgId }}>New invoice</Link></Button>
      ) : can(role, "project:write") ? (
        <Button asChild><Link to="/orgs/$orgId/projects/new" params={{ orgId }}>New project</Link></Button>
      ) : null}
    </>
  );
}

function MoneyOverview({ orgId, role }: { orgId: string; role: Role }) {
  return (
    <div className="space-y-4">
      <div className="grid gap-px overflow-hidden rounded-2xl border bg-border shadow-glow sm:grid-cols-2 lg:grid-cols-4">
        <StatTile title="Outstanding"><OutstandingStat orgId={orgId} /></StatTile>
        <StatTile title="Overdue"><OverdueStat orgId={orgId} /></StatTile>
        <StatTile title="Revenue this month"><MonthRevenueStat orgId={orgId} /></StatTile>
        <StatTile title="Retainer MRR"><MrrStat orgId={orgId} /></StatTile>
      </div>
      <div className="grid gap-4 lg:grid-cols-3">
        <Widget
          title="Revenue"
          description="Last 12 months, after credit notes and without GST"
          className="lg:col-span-2"
          skeletonClassName="h-80"
          action={<Link to="/orgs/$orgId/reports" params={{ orgId }} className={LINK}>Reports by client</Link>}
        >
          <RevenueWidget orgId={orgId} />
        </Widget>
        <Widget
          title="Outstanding by age"
          skeletonClassName="h-60"
          action={<Link to="/orgs/$orgId/receivables" params={{ orgId }} className={LINK}>All receivables</Link>}
        >
          <AgingWidget orgId={orgId} />
        </Widget>
        <Widget title="Overdue invoices" description="Oldest first" className="lg:col-span-2" skeletonClassName="h-60">
          <OverdueWidget orgId={orgId} />
        </Widget>
        <Widget title="Top clients" description="Share of revenue, last 12 months" skeletonClassName="h-60">
          <TopClientsWidget orgId={orgId} />
        </Widget>
        {can(role, "margin:read") ? (
          <Widget title="Project margin" description="Lowest first" className="lg:col-span-2" skeletonClassName="h-60">
            <MarginWidget orgId={orgId} />
          </Widget>
        ) : null}
        {can(role, "payment:read") ? (
          <Widget
            title="Recent payments"
            skeletonClassName="h-60"
            action={<Link to="/orgs/$orgId/payments" params={{ orgId }} className={LINK}>All payments</Link>}
          >
            <PaymentsWidget orgId={orgId} />
          </Widget>
        ) : null}
      </div>
    </div>
  );
}

/** For roles that cannot see reports: the records they can open, with no totals or balances. */
function WorkOverview({ orgId }: { orgId: string }) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Widget
        title="Recent invoices"
        skeletonClassName="h-60"
        action={<Link to="/orgs/$orgId/invoices" params={{ orgId }} className={LINK}>All invoices</Link>}
      >
        <RecentInvoicesWidget orgId={orgId} />
      </Widget>
      <Widget
        title="Active projects"
        skeletonClassName="h-60"
        action={<Link to="/orgs/$orgId/projects" params={{ orgId }} className={LINK}>All projects</Link>}
      >
        <ActiveProjectsWidget orgId={orgId} />
      </Widget>
    </div>
  );
}
