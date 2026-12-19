import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";

import { Money } from "@/components/Money";
import { StatusBadge } from "@/components/StatusBadge";

type Invoice = components["schemas"]["InvoiceOut"];

/** Shown only when the API sent balances: issued invoices, for roles that may read payments. */
export function BalancePanel({ orgId, invoice, canRecord }: { orgId: string; invoice: Invoice; canRecord: boolean }) {
  if (invoice.outstanding_paise == null || invoice.payment_status == null) return null;
  const overdue = invoice.days_overdue ?? 0;
  return (
    <section aria-labelledby="balance" className="mb-6 max-w-3xl rounded-md border p-4">
      <div className="mb-3 flex items-center gap-3">
        <h2 id="balance" className="text-lg font-semibold">Payment</h2>
        <StatusBadge status={invoice.payment_status} />
        {overdue > 0 ? <span className="text-sm text-destructive">{overdue} days overdue</span> : null}
        {canRecord && invoice.outstanding_paise > 0 ? (
          <Button asChild size="sm" className="ml-auto">
            <Link to="/orgs/$orgId/payments/new" params={{ orgId }} search={{ client_id: invoice.client_id }}>Record payment</Link>
          </Button>
        ) : null}
      </div>
      <dl className="grid gap-x-8 gap-y-2 text-sm sm:grid-cols-4">
        <Row label="Credited"><Money paise={invoice.credited_paise ?? 0} /></Row>
        <Row label="Cash received"><Money paise={invoice.paid_cash_paise ?? 0} /></Row>
        <Row label="TDS settled"><Money paise={invoice.tds_settled_paise ?? 0} /></Row>
        <Row label="Outstanding"><Money paise={invoice.outstanding_paise} className="font-semibold" /></Row>
      </dl>
    </section>
  );
}

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5">{children}</dd>
    </div>
  );
}
