import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Skeleton } from "@workspace/ui/components/skeleton";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";
import { cn } from "@workspace/ui/lib/utils";
import type { ReactNode } from "react";

import { Money } from "@/components/Money";
import { StatusBadge } from "@/components/StatusBadge";
import { WidgetBoundary } from "@/components/Widget";
import { invoicesQuery } from "@/features/invoices/queries";
import { paymentsQuery } from "@/features/payments/queries";
import { METHOD_LABELS } from "@/features/payments/schemas";
import { projectsQuery } from "@/features/projects/queries";
import { formatPct } from "@/features/reports/components/MarginTable";
import { agingQuery, marginQuery, retainerReportQuery, revenueQuery } from "@/features/reports/queries";
import { reviewFilters } from "@/features/retainers/components/ReviewInbox";

import { RevenueChart } from "./RevenueChart";

const ROWS = 5;
const LINK = "text-primary underline-offset-4 hover:underline";

const count = (n: number, one: string) => `${String(n)} ${n === 1 ? one : `${one}s`}`;
const share = (part: number, whole: number) => `${String(Math.round((part / whole) * 100))}%`;

function Note({ children }: { children: ReactNode }) {
  return <p className="text-sm text-muted-foreground">{children}</p>;
}

/** Retainer drafts wait for a person to issue them. Nothing is shown when there are none. */
export function DraftsPrompt({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(invoicesQuery(orgId, reviewFilters, 100));
  const n = data.items.length;
  if (n === 0) return null;
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-primary/30 bg-primary/10 p-4">
      <p className="text-sm">
        <span className="font-semibold">{data.next_cursor ? `More than ${String(n)} retainer drafts` : count(n, "retainer draft")}</span>{" "}
        {n === 1 ? "is" : "are"} waiting to be issued.
      </p>
      <Button size="sm" variant="outline" asChild>
        <Link to="/orgs/$orgId/retainers/review" params={{ orgId }}>Review drafts</Link>
      </Button>
    </div>
  );
}

export function StatTile({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section aria-label={title} className="min-w-0 bg-card/80 p-5 backdrop-blur-xl">
      <h2 className="mb-1.5 text-xs font-medium tracking-wide text-muted-foreground uppercase">{title}</h2>
      <WidgetBoundary name={title} fallback={<Skeleton aria-label={`Loading ${title}`} className="h-13 w-full" />}>
        {children}
      </WidgetBoundary>
    </section>
  );
}

function Stat({ paise, note, alert = false }: { paise: number; note: string; alert?: boolean }) {
  return (
    <>
      <p className={cn("text-2xl font-semibold tracking-tight", alert && "text-destructive")}><Money paise={paise} /></p>
      <p className="mt-1 text-xs text-muted-foreground">{note}</p>
    </>
  );
}

export function OutstandingStat({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(agingQuery(orgId));
  const invoices = data.clients.reduce((n, c) => n + c.invoices.length, 0);
  return (
    <Stat
      paise={data.totals.total}
      note={invoices === 0 ? "Nothing is outstanding" : `${count(invoices, "invoice")} from ${count(data.clients.length, "client")}`}
    />
  );
}

/** Overdue means past the due date; "not yet due" money is left out. */
export function OverdueStat({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(agingQuery(orgId));
  const overdue = data.totals.total - data.totals.current;
  return (
    <Stat
      paise={overdue}
      alert={overdue > 0}
      note={overdue > 0 ? `${share(overdue, data.totals.total)} of what is outstanding` : "Nothing is overdue"}
    />
  );
}

/** The running month is compared in words only: a part month against a full one is not a trend. */
export function MonthRevenueStat({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(revenueQuery(orgId));
  const previous = data.totals_by_month.at(-2);
  return (
    <>
      <p className="text-2xl font-semibold tracking-tight"><Money paise={data.totals_by_month.at(-1) ?? 0} /></p>
      <p className="mt-1 text-xs text-muted-foreground">{previous === undefined ? "So far" : <>So far. Last month: <Money paise={previous} /></>}</p>
    </>
  );
}

export function MrrStat({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(retainerReportQuery(orgId));
  return (
    <Stat
      paise={data.mrr_paise}
      note={`${count(data.active_count, "active retainer")}${data.paused_count > 0 ? `, ${String(data.paused_count)} paused` : ""}`}
    />
  );
}

export function RevenueWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(revenueQuery(orgId));
  if (data.clients.length === 0) return <Note>No revenue yet. Issued invoices appear here.</Note>;
  return (
    <div className="space-y-4">
      <p className="text-2xl font-semibold tracking-tight"><Money paise={data.total_paise} /></p>
      <RevenueChart months={data.months.map((month, i) => ({ month, paise: data.totals_by_month[i] ?? 0 }))} />
    </div>
  );
}

function BarRow({ label, value, fraction, barClassName }: { label: ReactNode; value: ReactNode; fraction: number; barClassName: string }) {
  return (
    <li className="space-y-1.5">
      <div className="flex items-baseline justify-between gap-3 text-sm">
        <span className="min-w-0 truncate">{label}</span>
        <span className="shrink-0">{value}</span>
      </div>
      <div className="h-2 rounded-r-[4px] bg-muted" aria-hidden="true">
        <div className={cn("h-full rounded-r-[4px]", barClassName)} style={{ width: `${String(Math.min(1, Math.max(0, fraction)) * 100)}%` }} />
      </div>
    </li>
  );
}

const AGES = [
  ["current", "Not due yet"],
  ["d1_30", "1 to 30 days late"],
  ["d31_60", "31 to 60 days late"],
  ["d61_90", "61 to 90 days late"],
  ["d90_plus", "Over 90 days late"],
] as const;

export function AgingWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(agingQuery(orgId));
  if (data.totals.total === 0) return <Note>Nothing is outstanding.</Note>;
  return (
    <ul className="space-y-7">
      {AGES.map(([key, label]) => (
        <BarRow
          key={key}
          label={label}
          value={<Money paise={data.totals[key]} />}
          fraction={data.totals[key] / data.totals.total}
          barClassName={key === "current" ? "bg-muted-foreground/60" : "bg-destructive"}
        />
      ))}
    </ul>
  );
}

/** The latest invoices first: those are the ones to chase. */
export function OverdueWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(agingQuery(orgId));
  const overdue = data.clients
    .flatMap((c) => c.invoices.filter((i) => i.days_overdue > 0).map((i) => ({ ...i, client_id: c.client_id, client_name: c.client_name })))
    .sort((a, b) => b.days_overdue - a.days_overdue);
  if (overdue.length === 0) return <Note>Nothing is overdue.</Note>;
  return (
    <div className="space-y-3">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Invoice</TableHead>
            <TableHead className="hidden sm:table-cell">Client</TableHead>
            <TableHead className="text-right">Days late</TableHead>
            <TableHead className="text-right">Outstanding</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {overdue.slice(0, ROWS).map((i) => (
            <TableRow key={i.invoice_id}>
              <TableCell>
                <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: i.invoice_id }} className={LINK}>{i.number}</Link>
                {/* The client column does not fit on a phone beside the amount. */}
                <span className="block max-w-32 truncate text-xs text-muted-foreground sm:hidden">{i.client_name}</span>
              </TableCell>
              <TableCell className="hidden max-w-48 truncate sm:table-cell">
                <Link to="/orgs/$orgId/clients/$clientId" params={{ orgId, clientId: i.client_id }} className="underline-offset-4 hover:underline">{i.client_name}</Link>
              </TableCell>
              <TableCell className="text-right tabular-nums">{i.days_overdue}</TableCell>
              <TableCell className="text-right"><Money paise={i.outstanding_paise} /></TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      {overdue.length > ROWS ? <p className="text-xs text-muted-foreground">The {ROWS} oldest of {overdue.length} overdue invoices.</p> : null}
    </div>
  );
}

export function TopClientsWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(revenueQuery(orgId));
  // A client whose credit notes outweigh its invoices has no meaningful share.
  const top = data.clients.filter((c) => c.total_paise > 0).slice(0, ROWS);
  if (top.length === 0 || data.total_paise <= 0) return <Note>No revenue yet.</Note>;
  return (
    <ul className="space-y-4">
      {top.map((c) => (
        <BarRow
          key={c.client_id}
          label={<Link to="/orgs/$orgId/clients/$clientId" params={{ orgId, clientId: c.client_id }} className={LINK}>{c.client_name}</Link>}
          value={<><Money paise={c.total_paise} /> <span className="inline-block w-10 text-right text-muted-foreground tabular-nums">{share(c.total_paise, data.total_paise)}</span></>}
          fraction={c.total_paise / data.total_paise}
          barClassName="bg-primary"
        />
      ))}
    </ul>
  );
}

/** The lowest margins first: those are the projects worth a look. */
export function MarginWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(marginQuery(orgId));
  const rows = data.projects
    .filter((p) => p.revenue_taxable_paise !== 0 || p.cost_paise !== 0)
    .sort((a, b) => a.margin_paise - b.margin_paise)
    .slice(0, ROWS);
  if (rows.length === 0) return <Note>No project revenue or costs yet.</Note>;
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        <Money paise={data.totals.margin_paise} className="font-semibold text-foreground" /> across all projects, {formatPct(data.totals.margin_pct)}
      </p>
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Project</TableHead>
            <TableHead className="hidden text-right sm:table-cell">Revenue</TableHead>
            <TableHead className="hidden text-right sm:table-cell">Cost</TableHead>
            <TableHead className="text-right">Margin</TableHead>
            <TableHead className="text-right">Margin %</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((p) => (
            <TableRow key={p.project_id}>
              <TableCell className="max-w-28 truncate sm:max-w-48">
                <Link to="/orgs/$orgId/projects/$projectId" params={{ orgId, projectId: p.project_id }} className={LINK}>{p.code} {p.name}</Link>
              </TableCell>
              <TableCell className="hidden text-right sm:table-cell"><Money paise={p.revenue_taxable_paise} /></TableCell>
              <TableCell className="hidden text-right sm:table-cell"><Money paise={p.cost_paise} /></TableCell>
              <TableCell className={cn("text-right", p.margin_paise < 0 && "text-destructive")}><Money paise={p.margin_paise} /></TableCell>
              <TableCell className="text-right tabular-nums">{formatPct(p.margin_pct)}</TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </div>
  );
}

function ListRow({ title, detail, aside }: { title: ReactNode; detail: ReactNode; aside: ReactNode }) {
  return (
    <li className="flex items-center justify-between gap-3 py-2.5 text-sm first:pt-0 last:pb-0">
      <div className="min-w-0">
        <p className="truncate">{title}</p>
        <p className="truncate text-xs text-muted-foreground">{detail}</p>
      </div>
      <div className="shrink-0 text-right">{aside}</div>
    </li>
  );
}

export function PaymentsWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(paymentsQuery(orgId, {}, ROWS));
  if (data.items.length === 0) return <Note>No payments yet.</Note>;
  return (
    <ul className="divide-y">
      {data.items.map((p) => (
        <ListRow
          key={p.id}
          title={<Link to="/orgs/$orgId/payments/$paymentId" params={{ orgId, paymentId: p.id }} className={LINK}>{p.client_name}</Link>}
          detail={`${p.received_on}, ${METHOD_LABELS[p.method]}`}
          aside={
            <>
              <Money paise={p.amount_paise} />
              {p.unapplied_paise > 0 ? <p className="text-xs text-muted-foreground"><Money paise={p.unapplied_paise} /> unapplied</p> : null}
            </>
          }
        />
      ))}
    </ul>
  );
}

export function RecentInvoicesWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(invoicesQuery(orgId, {}, ROWS));
  if (data.items.length === 0) return <Note>No invoices yet.</Note>;
  return (
    <ul className="divide-y">
      {data.items.map((i) => (
        <ListRow
          key={i.id}
          title={<Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: i.id }} className={LINK}>{i.number ?? "Draft"}</Link>}
          detail={i.client_name}
          aside={<span className="flex items-center gap-3"><StatusBadge status={i.status} /><Money paise={i.total_paise} /></span>}
        />
      ))}
    </ul>
  );
}

export function ActiveProjectsWidget({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(projectsQuery(orgId, { page: 1, limit: ROWS, sort: "-created_at", status: "active" }));
  if (data.items.length === 0) return <Note>No active projects.</Note>;
  return (
    <ul className="divide-y">
      {data.items.map((p) => (
        <ListRow
          key={p.id}
          title={<Link to="/orgs/$orgId/projects/$projectId" params={{ orgId, projectId: p.id }} className={LINK}>{p.code} {p.name}</Link>}
          detail={p.client_name}
          aside={p.end_date ? <span className="text-xs text-muted-foreground">Ends {p.end_date}</span> : null}
        />
      ))}
    </ul>
  );
}
