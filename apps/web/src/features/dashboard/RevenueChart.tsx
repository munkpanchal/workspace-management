import { cn } from "@workspace/ui/lib/utils";
import { useState, type KeyboardEvent } from "react";

import { Money } from "@/components/Money";
import { monthLabel } from "@/features/reports/components/RevenueTable";
import { formatPaiseCompact } from "@/lib/money";

import { axisTicks } from "./axis";

export interface MonthRevenue {
  month: string; // first day, "2026-04-01"
  paise: number;
}

/** One column per month. The last month is still running, so it is drawn faded. */
export function RevenueChart({ months }: { months: MonthRevenue[] }) {
  const [active, setActive] = useState<number | null>(null);
  const ticks = axisTicks(months.map((m) => m.paise));
  const min = ticks[0] ?? 0;
  const max = ticks.at(-1) ?? 1;
  const pct = (paise: number) => ((paise - min) / (max - min)) * 100;
  const last = months.length - 1;
  const shown = active === null ? undefined : months[active];

  function onKeyDown(e: KeyboardEvent) {
    if (e.key === "Escape") setActive(null);
    if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
    e.preventDefault();
    const step = e.key === "ArrowLeft" ? -1 : 1;
    setActive((i) => Math.min(last, Math.max(0, (i ?? last) + step)));
  }

  return (
    <div className="space-y-3">
      <table className="sr-only">
        <caption>Revenue by month</caption>
        <tbody>
          {months.map((m) => (
            <tr key={m.month}>
              <th scope="row">{monthLabel(m.month)}</th>
              <td><Money paise={m.paise} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <div
        role="group"
        aria-label="Revenue chart. Use the left and right arrow keys to read each month."
        tabIndex={0}
        className="rounded-md pt-2 outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
        onFocus={() => { setActive((i) => i ?? last); }}
        onBlur={() => { setActive(null); }}
        onKeyDown={onKeyDown}
        onPointerLeave={() => { setActive(null); }}
      >
        <div className="relative ml-14 h-48" aria-hidden="true">
          {ticks.map((t) => (
            <div key={t} className={cn("absolute inset-x-0 border-t", t === 0 && "border-muted-foreground/50")} style={{ bottom: `${String(pct(t))}%` }}>
              <span className="absolute right-full -translate-y-1/2 pr-2 text-xs whitespace-nowrap text-muted-foreground tabular-nums">{formatPaiseCompact(t)}</span>
            </div>
          ))}
          <div className="absolute inset-0 flex">
            {months.map((m, i) => (
              <div key={m.month} data-month={m.month} className={cn("relative flex-1", active === i && "bg-foreground/5")} onPointerEnter={() => { setActive(i); }}>
                <div
                  className={cn(
                    "absolute left-1/2 w-3/5 max-w-6 -translate-x-1/2",
                    m.paise < 0 ? "rounded-b-[4px]" : "rounded-t-[4px]",
                    // Mixed rather than translucent, so gridlines do not show through.
                    i === last ? "bg-[color-mix(in_oklab,var(--primary)_45%,var(--background))]" : "bg-primary",
                  )}
                  style={{ bottom: `${String(pct(Math.min(0, m.paise)))}%`, height: `${String(pct(Math.abs(m.paise)) - pct(0))}%` }}
                />
              </div>
            ))}
          </div>
          {shown && active !== null ? (
            // Shifted by its own position, so it never runs past either edge of the plot.
            <div
              className="pointer-events-none absolute z-10 rounded-md border bg-popover px-2.5 py-1.5 whitespace-nowrap text-popover-foreground shadow-md"
              style={{
                left: `${String(((active + 0.5) / months.length) * 100)}%`,
                transform: `translateX(-${String(((active + 0.5) / months.length) * 100)}%)`,
                bottom: `calc(${String(pct(Math.max(0, shown.paise)))}% + 8px)`,
              }}
            >
              <Money paise={shown.paise} className="block text-sm font-semibold" />
              <span className="text-xs text-muted-foreground">{monthLabel(shown.month)}{active === last ? ", so far" : ""}</span>
            </div>
          ) : null}
        </div>
        <div className="mt-2 ml-14 flex text-center text-xs text-muted-foreground" aria-hidden="true">
          {months.map((m, i) => {
            const [name, year] = monthLabel(m.month).split(" ");
            return (
              <span key={m.month} className="flex-1">
                <span className={cn(i % 2 === 1 && "hidden sm:inline")}>{name}</span>
                {i === 0 || name === "Jan" ? <span className="block">20{year}</span> : null}
              </span>
            );
          })}
        </div>
      </div>
      <p className="text-xs text-muted-foreground">The faded column is the current month so far.</p>
    </div>
  );
}
