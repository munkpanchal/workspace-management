import { useQuery } from "@tanstack/react-query";

import { Money } from "@/components/Money";

import { clientSummaryQuery } from "../queries";

export function ClientBalances({ orgId, clientId }: { orgId: string; clientId: string }) {
  const { data } = useQuery(clientSummaryQuery(orgId, clientId));
  if (!data) return null;
  return (
    <section aria-labelledby="balances" className="mb-6 max-w-2xl">
      <h2 id="balances" className="mb-2 text-lg font-semibold">Balances</h2>
      <dl className="grid gap-x-8 gap-y-3 text-sm sm:grid-cols-3">
        <Stat label="Billed"><Money paise={data.billed_paise} /></Stat>
        <Stat label="Credited"><Money paise={data.credited_paise} /></Stat>
        <Stat label="Cash received"><Money paise={data.paid_cash_paise} /></Stat>
        <Stat label="TDS settled"><Money paise={data.tds_settled_paise} /></Stat>
        <Stat label="Outstanding"><Money paise={data.outstanding_paise} className="font-semibold" /></Stat>
        <Stat label="Unapplied credit"><Money paise={data.unapplied_paise} /></Stat>
      </dl>
    </section>
  );
}

function Stat({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5">{children}</dd>
    </div>
  );
}
