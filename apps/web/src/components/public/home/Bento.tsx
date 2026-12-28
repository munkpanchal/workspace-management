import type { CSSProperties, ReactNode } from "react";

import { cn } from "@workspace/ui/lib/utils";
import { CountUp, Reveal } from "./Reveal";

const d = (ms: number) => ({ "--d": `${String(ms)}ms` }) as CSSProperties;

function Card({ title, body, children, className, delay = 0 }: { title: string; body: string; children: ReactNode; className?: string; delay?: number }) {
  return (
    <Reveal delay={delay} className={cn("group h-full", className)}>
      <article className="flex h-full flex-col overflow-hidden rounded-3xl border bg-card transition-all duration-300 hover:-translate-y-1 hover:border-primary/40 hover:shadow-glow">
        <div aria-hidden="true" className="relative flex min-h-44 flex-1 items-center justify-center border-b bg-muted/40 p-6">
          {children}
        </div>
        <div className="p-6">
          <h3 className="text-lg font-semibold tracking-tight">{title}</h3>
          <p className="mt-2 text-sm leading-relaxed text-muted-foreground">{body}</p>
        </div>
      </article>
    </Reveal>
  );
}

function Bar({ label, w, tone, delay }: { label: string; w: number; tone: string; delay: number }) {
  return (
    <div className="flex items-center gap-3 text-xs">
      <span className="w-20 shrink-0 text-muted-foreground">{label}</span>
      <div className="h-6 flex-1 overflow-hidden rounded-full bg-border/60">
        <div className={cn("grow-x h-full rounded-full", tone)} style={{ width: `${String(w)}%`, ...d(delay) }} />
      </div>
    </div>
  );
}

const months = ["Aug", "Sep", "Oct", "Nov", "Dec"];
const aging = [
  { l: "1-30", h: 80, c: "bg-primary" },
  { l: "31-60", h: 55, c: "bg-primary/70" },
  { l: "61-90", h: 32, c: "bg-warning" },
  { l: "90+", h: 16, c: "bg-destructive" },
];
const roles = ["Owner", "Admin", "Finance", "Project manager", "Viewer"];

export function Bento() {
  return (
    <div className="grid gap-5 md:grid-cols-6">
      <Card
        className="md:col-span-3"
        title="GST invoices that add up"
        body="CGST and SGST when the place of supply is your own state, IGST when it is not. Every figure is worked out in whole paise, so totals never drift."
      >
        <div className="w-full max-w-sm space-y-4">
          <div>
            <p className="mb-1.5 text-xs text-muted-foreground">Same state</p>
            <div className="flex gap-1.5">
              <div className="grow-x flex h-8 flex-1 items-center justify-center rounded-l-full bg-primary text-xs font-medium text-primary-foreground" style={d(100)}>CGST 9%</div>
              <div className="grow-x flex h-8 flex-1 items-center justify-center rounded-r-full bg-primary/70 text-xs font-medium text-primary-foreground" style={d(250)}>SGST 9%</div>
            </div>
          </div>
          <div>
            <p className="mb-1.5 text-xs text-muted-foreground">Another state</p>
            <div className="grow-x flex h-8 items-center justify-center rounded-full bg-foreground text-xs font-medium text-background" style={d(400)}>IGST 18%</div>
          </div>
        </div>
      </Card>

      <Card
        className="md:col-span-3"
        title="Payments with TDS"
        body="Record what arrived and what the client withheld. TDS is suggested from the client's default rate, and one payment can settle several invoices."
        delay={100}
      >
        <div className="w-full max-w-sm">
          <div className="mb-2 flex items-baseline justify-between text-xs text-muted-foreground">
            <span>Invoice total</span>
            <span className="text-base font-semibold text-foreground">
              <CountUp to={118000} format={(n) => `₹${Math.round(n).toLocaleString("en-IN")}`} />
            </span>
          </div>
          <div className="flex h-9 gap-1 overflow-hidden rounded-full">
            <div className="grow-x flex w-[90%] items-center justify-center bg-success text-xs font-medium text-white" style={d(150)}>Received ₹1,08,000</div>
            <div className="grow-x flex w-[10%] items-center justify-center bg-warning text-xs font-medium text-white" style={d(450)}>TDS</div>
          </div>
        </div>
      </Card>

      <Card
        className="md:col-span-2"
        title="Retainers that bill themselves"
        body="A draft is created on each billing day. Issue it automatically or approve it from a review inbox. Missed months are flagged, never skipped quietly."
        delay={0}
      >
        <div className="flex gap-2">
          {months.map((m, i) => (
            <div key={m} className="pop flex w-11 flex-col items-center gap-1.5 rounded-xl border bg-card py-2 text-[11px]" style={d(100 + i * 160)}>
              <span className="text-muted-foreground">{m}</span>
              <span className={cn("grid size-5 place-items-center rounded-full text-[10px] text-white", i === 2 ? "bg-warning" : "bg-success")}>{i === 2 ? "!" : "✓"}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card
        className="md:col-span-2"
        title="Know who owes you"
        body="Every client's balance in one place, with an aging report that shows what is overdue and for how long."
        delay={100}
      >
        <div className="flex h-32 items-end gap-3">
          {aging.map((a, i) => (
            <div key={a.l} className="flex flex-col items-center gap-1.5">
              <div className="flex h-24 items-end">
                <div className={cn("grow-y w-9 rounded-t-lg", a.c)} style={{ height: `${String(a.h)}%`, ...d(100 + i * 140) }} />
              </div>
              <span className="text-[10px] text-muted-foreground">{a.l}</span>
            </div>
          ))}
        </div>
      </Card>

      <Card
        className="md:col-span-2"
        title="Know what each project earns"
        body="Log freelancer, vendor and tool costs against a project and see the margin that is left, while there is still time to act on it."
        delay={200}
      >
        <div className="w-full max-w-xs space-y-3">
          <Bar label="Autumn" w={72} tone="bg-primary" delay={100} />
          <Bar label="Rebrand" w={54} tone="bg-primary/70" delay={250} />
          <Bar label="Web build" w={38} tone="bg-primary/45" delay={400} />
        </div>
      </Card>

      <Card
        className="md:col-span-6"
        title="The whole team, each with the right view"
        body="Five roles, enforced on the server. Owners see the whole company, finance runs the money, and project managers run the work."
      >
        <div className="flex flex-wrap justify-center gap-2.5">
          {roles.map((r, i) => (
            <span key={r} className="pop rounded-full border bg-card px-4 py-1.5 text-sm font-medium" style={d(100 + i * 120)}>
              {r}
            </span>
          ))}
        </div>
      </Card>
    </div>
  );
}
