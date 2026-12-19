import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Money } from "@/components/Money";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { formatBps } from "@/lib/money";

import { useDeleteRetainer, useEndRetainer, usePauseRetainer, usePeriodActions, useResumeRetainer } from "../mutations";
import { periodsQuery } from "../queries";
import { periodLabel } from "../schemas";

type Retainer = components["schemas"]["RetainerOut"];

const STATE_NOTE: Record<components["schemas"]["PeriodOut"]["state"], string> = {
  billed: "Billed",
  skipped: "Skipped",
  due: "Due: drafted by the next daily run",
  missed: "Older than the catch-up window",
};

export function RetainerDetail({ orgId, retainer, canWrite, onDeleted }: { orgId: string; retainer: Retainer; canWrite: boolean; onDeleted: () => void }) {
  const pause = usePauseRetainer(orgId, retainer.id);
  const resume = useResumeRetainer(orgId, retainer.id);
  const end = useEndRetainer(orgId, retainer.id);
  const remove = useDeleteRetainer(orgId, retainer.id);
  const { data: periods } = useSuspenseQuery(periodsQuery(orgId, retainer.id));
  const { bill, skip, reopen } = usePeriodActions(orgId);
  const busy = bill.isPending || skip.isPending || reopen.isPending;
  const open = retainer.status !== "ended";

  return (
    <>
      <PageHeader
        title={retainer.title}
        description={retainer.client_name}
        actions={
          <>
            <StatusBadge status={retainer.status} />
            {canWrite && open ? (
              <>
                <Button variant="outline" asChild>
                  <Link to="/orgs/$orgId/retainers/$retainerId/edit" params={{ orgId, retainerId: retainer.id }}>Edit</Link>
                </Button>
                {retainer.status === "active" ? (
                  <Button variant="outline" disabled={pause.isPending} onClick={() => { pause.mutate(); }}>Pause</Button>
                ) : (
                  <ConfirmDialog
                    trigger={<Button variant="outline" disabled={resume.isPending}>Resume</Button>}
                    title="Resume this retainer?"
                    description="Months that fell due while it was paused are skipped, not billed. You can re-open any of them from the list below."
                    confirmLabel="Resume"
                    onConfirm={() => { resume.mutate(); }}
                  />
                )}
                <ConfirmDialog
                  trigger={<Button variant="outline">End</Button>}
                  title="End this retainer?"
                  description="No more invoices are drafted, and it cannot be started again. Invoices already drafted or issued are not changed."
                  confirmLabel="End retainer"
                  onConfirm={() => { end.mutate(); }}
                />
              </>
            ) : null}
            {canWrite && retainer.periods_billed === 0 && periods.every((p) => p.state !== "skipped") ? (
              <ConfirmDialog
                trigger={<Button variant="outline">Delete</Button>}
                title="Delete this retainer?"
                description="It has not billed anything yet. This cannot be undone."
                confirmLabel="Delete retainer"
                onConfirm={() => { remove.mutate(undefined, { onSuccess: onDeleted }); }}
              />
            ) : null}
          </>
        }
      />
      <dl className="mb-6 grid max-w-3xl gap-x-8 gap-y-3 text-sm sm:grid-cols-4">
        <Item label="Monthly amount"><Money paise={retainer.monthly_amount_paise} /></Item>
        <Item label="GST">{formatBps(retainer.gst_rate_bps)}</Item>
        <Item label="SAC">{retainer.sac_code}</Item>
        <Item label="Billing day">{String(retainer.billing_day)}</Item>
        <Item label="Starts">{retainer.start_date}</Item>
        <Item label="Ends">{retainer.end_date}</Item>
        <Item label="Auto issue">{retainer.auto_issue ? "Yes" : "No, drafts wait for review"}</Item>
      </dl>
      <h2 className="mb-2 text-lg font-semibold">Months</h2>
      {periods.length === 0 ? (
        <p className="text-sm text-muted-foreground">Nothing is due yet.</p>
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>Month</TableHead>
              <TableHead>State</TableHead>
              <TableHead>Invoice</TableHead>
              <TableHead><span className="sr-only">Actions</span></TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {periods.map((p) => (
              <TableRow key={p.period_start}>
                <TableCell>{periodLabel(p.period_start)}</TableCell>
                <TableCell>{STATE_NOTE[p.state]}</TableCell>
                <TableCell>
                  {p.invoice_id ? (
                    <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: p.invoice_id }} className="text-primary underline-offset-4 hover:underline">
                      {p.invoice_number ?? "Draft"}
                    </Link>
                  ) : null}
                </TableCell>
                <TableCell className="text-right">
                  {canWrite && p.state === "missed" ? (
                    <span className="flex justify-end gap-2">
                      <Button size="sm" disabled={busy} onClick={() => { bill.mutate({ retainerId: retainer.id, period: p.period_start }); }}>Bill now</Button>
                      <Button size="sm" variant="outline" disabled={busy} onClick={() => { skip.mutate({ retainerId: retainer.id, period: p.period_start }); }}>Skip</Button>
                    </span>
                  ) : null}
                  {canWrite && p.state === "skipped" ? (
                    <Button size="sm" variant="outline" disabled={busy} onClick={() => { reopen.mutate({ retainerId: retainer.id, period: p.period_start }); }}>Re-open</Button>
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
    </>
  );
}

function Item({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5">{children || "Not set"}</dd>
    </div>
  );
}
