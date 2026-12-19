import { Money } from "@/components/Money";
import type { Totals } from "@/lib/gst";

/** `mode` null means the supply type is unknown, so tax is not shown as zero but as pending. */
export function TotalsSummary({ totals, mode }: { totals: Totals; mode: "intra" | "inter" | null }) {
  const row = "flex justify-between gap-8";
  return (
    <dl className="ml-auto w-72 space-y-1 text-sm" aria-label="Invoice totals">
      <div className={row}>
        <dt className="text-muted-foreground">Subtotal</dt>
        <dd><Money paise={totals.subtotal} /></dd>
      </div>
      {mode === "intra" ? (
        <>
          <div className={row}><dt className="text-muted-foreground">CGST</dt><dd><Money paise={totals.cgst} /></dd></div>
          <div className={row}><dt className="text-muted-foreground">SGST</dt><dd><Money paise={totals.sgst} /></dd></div>
        </>
      ) : null}
      {mode === "inter" ? (
        <div className={row}><dt className="text-muted-foreground">IGST</dt><dd><Money paise={totals.igst} /></dd></div>
      ) : null}
      {mode === null ? (
        <div className={row}><dt className="text-muted-foreground">GST</dt><dd className="text-muted-foreground">Set your state in Settings</dd></div>
      ) : null}
      <div className={`${row} border-t pt-1 text-base font-semibold`}>
        <dt>Total</dt>
        <dd><Money paise={totals.total} /></dd>
      </div>
    </dl>
  );
}
