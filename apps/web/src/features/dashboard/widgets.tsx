import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";

import { Money } from "@/components/Money";
import { formatPct } from "@/features/reports/components/MarginTable";
import { agingQuery, marginQuery, retainerReportQuery, revenueQuery } from "@/features/reports/queries";

const OVERDUE_ROWS = 5;
const MARGIN_ROWS = 5;

/** Overdue means past the due date; "not yet due" money is left out. */
export function OverdueWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery({
    ...agingQuery(orgId),
    select: (report) => ({
      total: report.totals.d1_30 + report.totals.d31_60 + report.totals.d61_90 + report.totals.d90_plus,
      rows: report.clients
        .flatMap((c) => c.invoices.filter((i) => i.days_overdue > 0).map((i) => ({ ...i, client_name: c.client_name })))
        .sort((a, b) => b.days_overdue - a.days_overdue)
        .slice(0, OVERDUE_ROWS),
    }),
  });
  if (data.total === 0) return <p className="text-sm text-muted-foreground">Nothing is overdue.</p>;
  return (
    <div className="space-y-3">
      <p className="text-2xl font-semibold"><Money paise={data.total} /></p>
      <ul className="space-y-1 text-sm">
        {data.rows.map((i) => (
          <li key={i.invoice_id} className="flex justify-between gap-3">
            <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: i.invoice_id }} className="text-primary underline-offset-4 hover:underline">
              {i.number}
            </Link>
            <span className="truncate text-muted-foreground">{i.client_name}</span>
            <span className="tabular-nums text-muted-foreground">{i.days_overdue} days</span>
            <Money paise={i.outstanding_paise} />
          </li>
        ))}
      </ul>
      <Link to="/orgs/$orgId/receivables" params={{ orgId }} className="text-sm text-primary underline-offset-4 hover:underline">
        Full receivables report
      </Link>
    </div>
  );
}

const SHORT_MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

export function RevenueWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery({
    ...revenueQuery(orgId),
    select: (report) => ({
      total: report.total_paise,
      top: report.clients.slice(0, 3),
      months: report.months.map((m, i) => ({ month: m, paise: report.totals_by_month[i] ?? 0 })),
    }),
  });
  const peak = Math.max(1, ...data.months.map((m) => m.paise));
  return (
    <div className="space-y-3">
      <p className="text-2xl font-semibold"><Money paise={data.total} /> <span className="text-sm font-normal text-muted-foreground">in the last 12 months</span></p>
      <ul className="space-y-1 text-xs" aria-label="Revenue by month">
        {data.months.map((m) => (
          <li key={m.month} className="flex items-center gap-2">
            <span className="w-14 text-muted-foreground">{SHORT_MONTHS[Number(m.month.slice(5, 7)) - 1]} {m.month.slice(2, 4)}</span>
            <span className="h-2 rounded bg-primary/70" style={{ width: `${String(Math.max(0, (m.paise / peak) * 60))}%` }} aria-hidden="true" />
            <Money paise={m.paise} className="ml-auto" />
          </li>
        ))}
      </ul>
      {data.top.length > 0 ? (
        <p className="text-sm text-muted-foreground">Top clients: {data.top.map((c) => c.client_name).join(", ")}</p>
      ) : null}
      <Link to="/orgs/$orgId/reports" params={{ orgId }} className="text-sm text-primary underline-offset-4 hover:underline">
        Revenue by client and month
      </Link>
    </div>
  );
}

/** The lowest margins first: those are the projects worth a look. */
export function MarginWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery({
    ...marginQuery(orgId),
    select: (report) => ({
      totals: report.totals,
      rows: report.projects
        .filter((p) => p.revenue_taxable_paise !== 0 || p.cost_paise !== 0)
        .sort((a, b) => a.margin_paise - b.margin_paise)
        .slice(0, MARGIN_ROWS),
    }),
  });
  if (data.rows.length === 0) return <p className="text-sm text-muted-foreground">No project revenue or costs yet.</p>;
  return (
    <div className="space-y-3">
      <p className="text-2xl font-semibold">
        <Money paise={data.totals.margin_paise} /> <span className="text-sm font-normal text-muted-foreground">margin, {formatPct(data.totals.margin_pct)}</span>
      </p>
      <ul className="space-y-1 text-sm">
        {data.rows.map((p) => (
          <li key={p.project_id} className="flex justify-between gap-3">
            <Link to="/orgs/$orgId/projects/$projectId" params={{ orgId, projectId: p.project_id }} className="truncate text-primary underline-offset-4 hover:underline">
              {p.code} {p.name}
            </Link>
            <span className="tabular-nums text-muted-foreground">{formatPct(p.margin_pct)}</span>
            <Money paise={p.margin_paise} className={p.margin_paise < 0 ? "text-destructive" : ""} />
          </li>
        ))}
      </ul>
    </div>
  );
}

export function MrrWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(retainerReportQuery(orgId));
  return (
    <div className="space-y-1">
      <p className="text-2xl font-semibold"><Money paise={data.mrr_paise} /></p>
      <p className="text-sm text-muted-foreground">
        from {data.active_count} active {data.active_count === 1 ? "retainer" : "retainers"}
        {data.paused_count > 0 ? `, ${String(data.paused_count)} paused` : ""}
      </p>
      <Link to="/orgs/$orgId/retainers" params={{ orgId }} className="text-sm text-primary underline-offset-4 hover:underline">
        Retainers
      </Link>
    </div>
  );
}
