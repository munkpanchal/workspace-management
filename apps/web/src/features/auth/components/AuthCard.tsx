import { Link } from "@tanstack/react-router";
import type { ReactNode } from "react";

import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";

const rows = [
  { client: "Northwind", ref: "NS/26-27/00142", status: "Paid", tone: "bg-emerald-400/20 text-emerald-200", amount: "₹1,18,000" },
  { client: "Acme Studio", ref: "NS/26-27/00143", status: "Due today", tone: "bg-amber-300/20 text-amber-100", amount: "₹64,500" },
  { client: "Orbit Labs", ref: "NS/26-27/00139", status: "Overdue", tone: "bg-rose-400/20 text-rose-200", amount: "₹92,000" },
];

/** The preview is illustrative only: a picture of the product, not live data. */
function BrandPanel() {
  return (
    <aside className="relative hidden flex-col justify-between overflow-hidden bg-[oklch(0.36_0.16_277)] p-12 text-white lg:flex">
      <Link to="/" aria-label="Apna Lekha Jokha home" className="inline-flex w-fit rounded-md">
        <Logo reversed />
      </Link>

      <div aria-hidden="true" className="max-w-lg">
        <p className="text-xs font-medium tracking-[0.2em] text-white/60 uppercase">Client → Project → Invoice → Payment</p>
        <p className="mt-6 text-5xl leading-[1.05] font-semibold tracking-tight xl:text-6xl">
          Every client.
          <span className="block">Every project.</span>
          <span className="block text-white/55">Every rupee.</span>
        </p>
        <p className="mt-6 max-w-md text-lg text-white/70">Run your whole company from books that add up, with the right view for each person on the team.</p>

        <div className="relative mt-12">
          <div className="rounded-2xl border border-white/15 bg-white/10 backdrop-blur-sm">
            <div className="border-b border-white/10 px-5 py-3.5 text-sm text-white/60">
              Northwind <span className="px-1 text-white/30">/</span> <span className="text-white">Autumn campaign</span>
            </div>
            <ul>
              {rows.map((r) => (
                <li key={r.ref} className="flex items-center gap-3 border-b border-white/10 px-5 py-3.5 text-sm last:border-b-0">
                  <span className="flex-1 text-white">
                    {r.client} <span className="ml-1 text-white/40">{r.ref}</span>
                  </span>
                  <span className={`rounded-full px-2.5 py-0.5 text-xs ${r.tone}`}>{r.status}</span>
                  <span className="w-24 text-right font-medium tabular-nums">{r.amount}</span>
                </li>
              ))}
            </ul>
          </div>
          <div className="absolute -top-8 -right-6 rounded-xl border border-white/15 bg-[oklch(0.3_0.14_277)] px-4 py-3 shadow-xl">
            <p className="text-xs text-white/60">Collected this month</p>
            <p className="mt-1 text-2xl font-semibold tabular-nums">₹6.2L</p>
          </div>
        </div>
      </div>

      <p className="text-sm text-white/50">© 2026 Apna Lekha Jokha. Built for Indian service companies.</p>
    </aside>
  );
}

export function AuthCard({ title, description, children }: { title: string; description?: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen bg-background lg:grid-cols-2">
      <BrandPanel />
      <main className="relative flex flex-col px-6 py-10 sm:px-12">
        <div className="flex items-center">
          <Link to="/" aria-label="Apna Lekha Jokha home" className="lg:hidden">
            <Logo />
          </Link>
          <div className="ml-auto">
            <ThemeToggle />
          </div>
        </div>
        <div className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center py-10">
          <h1 className="text-4xl font-semibold tracking-tight">{title}</h1>
          {description ? <p className="mt-3 text-base text-muted-foreground">{description}</p> : null}
          <div className="mt-10">{children}</div>
        </div>
      </main>
    </div>
  );
}
