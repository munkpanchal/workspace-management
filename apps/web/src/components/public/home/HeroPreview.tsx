import { BellIcon, CreditCardIcon, RepeatIcon } from "@workspace/ui/components/icons";

import { CountUp, Reveal } from "./Reveal";

const lakh = (n: number) => `₹${n.toFixed(1)}L`;
const bars = [34, 48, 41, 62, 55, 74, 68, 92];
const rows = [
  { client: "Northwind", ref: "NS/26-27/00142", status: "Paid", cls: "bg-success/15 text-success" },
  { client: "Acme Studio", ref: "NS/26-27/00143", status: "Due today", cls: "bg-warning/15 text-warning" },
  { client: "Orbit Labs", ref: "NS/26-27/00139", status: "Overdue", cls: "bg-destructive/15 text-destructive" },
];

/** A picture of the product with made-up figures. Decorative, so hidden from assistive tech. */
export function HeroPreview() {
  return (
    <div aria-hidden="true" className="relative mx-auto w-full max-w-xl">
      {/* Slow concentric rings behind the card. */}
      <div className="ring-spin pointer-events-none absolute top-1/2 left-1/2 size-[135%] -translate-x-1/2 -translate-y-1/2 rounded-full border border-dashed border-primary/20" />
      <div className="pointer-events-none absolute top-1/2 left-1/2 size-[105%] -translate-x-1/2 -translate-y-1/2 rounded-full border border-primary/10" />

      <Reveal className="relative rounded-3xl border bg-card p-5 shadow-glow">
        <div className="flex items-center gap-1.5 pb-4">
          <span className="size-2.5 rounded-full bg-border" />
          <span className="size-2.5 rounded-full bg-border" />
          <span className="size-2.5 rounded-full bg-border" />
          <span className="ml-3 text-xs text-muted-foreground">Northstar Co / Dashboard</span>
        </div>

        <div className="grid grid-cols-3 gap-3">
          {[
            { k: "Outstanding", v: 12.4 },
            { k: "Overdue", v: 1.8 },
            { k: "Retainer MRR", v: 6.2 },
          ].map(({ k, v }) => (
            <div key={k} className="rounded-2xl border bg-background p-3">
              <p className="text-[10px] tracking-wide text-muted-foreground uppercase">{k}</p>
              <p className="mt-1 text-xl font-semibold">
                <CountUp to={v} format={lakh} />
              </p>
            </div>
          ))}
        </div>

        <div className="mt-3 rounded-2xl border bg-background p-3">
          <div className="flex items-baseline justify-between">
            <p className="text-xs font-medium">Revenue, last 8 months</p>
            <p className="text-xs text-success">+18%</p>
          </div>
          <div className="mt-3 flex h-28 items-end gap-2">
            {bars.map((h, i) => (
              <div
                key={i}
                className="grow-y flex-1 rounded-t-lg bg-primary"
                style={{ height: `${String(h)}%`, opacity: 0.35 + i * 0.09, "--d": `${String(300 + i * 90)}ms` } as React.CSSProperties}
              />
            ))}
          </div>
        </div>

        <ul className="mt-3 divide-y rounded-2xl border bg-background">
          {rows.map((r) => (
            <li key={r.ref} className="flex items-center gap-3 px-3 py-2.5 text-sm">
              <span className="flex-1">
                {r.client} <span className="ml-1 text-xs text-muted-foreground">{r.ref}</span>
              </span>
              <span className={`rounded-full px-2.5 py-0.5 text-xs font-medium ${r.cls}`}>{r.status}</span>
            </li>
          ))}
        </ul>
      </Reveal>

      <Reveal delay={700} className="absolute -top-6 -right-4 sm:-right-10">
        <div className="float rounded-2xl border bg-card p-3.5 shadow-glow">
          <div className="flex items-center gap-3">
            <span className="grid size-9 place-items-center rounded-full bg-success/15 text-success">
              <CreditCardIcon className="size-4" />
            </span>
            <div>
              <p className="text-xs text-muted-foreground">Payment received</p>
              <p className="text-sm font-semibold">
                ₹1,08,000 <span className="font-normal text-muted-foreground">· TDS ₹10,000</span>
              </p>
            </div>
          </div>
        </div>
      </Reveal>

      <Reveal delay={950} className="absolute -bottom-14 -left-4 sm:-left-10">
        <div className="float rounded-2xl border bg-card p-3.5 shadow-glow" style={{ "--d": "-3s" } as React.CSSProperties}>
          <div className="flex items-center gap-3">
            <span className="relative grid size-9 place-items-center rounded-full bg-primary/10 text-primary">
              <RepeatIcon className="size-4" />
              <span className="pulse-dot absolute top-0 right-0 size-2 rounded-full text-primary">
                <span className="absolute inset-0 rounded-full bg-primary" />
              </span>
            </span>
            <div>
              <p className="text-xs text-muted-foreground">Retainer draft created</p>
              <p className="flex items-center gap-1.5 text-sm font-semibold">
                <BellIcon className="size-3.5" /> Ready for review
              </p>
            </div>
          </div>
        </div>
      </Reveal>
    </div>
  );
}
