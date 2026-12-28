import { CheckIcon } from "@workspace/ui/components/icons";
import { cn } from "@workspace/ui/lib/utils";
import type { ComponentType, ReactNode } from "react";

import { Reveal } from "./home/Reveal";

export interface Item {
  title: string;
  body: string;
  icon?: ComponentType<{ className?: string }>;
}

/** Eyebrow, headline and lead used at the top of every content section, so they share one rhythm. */
export function SectionHead({
  eyebrow,
  title,
  lead,
  className,
  children,
}: {
  eyebrow?: string;
  title: ReactNode;
  lead?: string;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <Reveal className={className}>
      {eyebrow ? (
        <p className="flex items-center gap-2 text-xs font-medium tracking-widest text-primary uppercase">
          <span aria-hidden="true" className="h-px w-6 bg-primary" />
          {eyebrow}
        </p>
      ) : null}
      <h2 className="mt-4 max-w-2xl text-3xl leading-tight font-semibold tracking-tight text-balance sm:text-4xl">{title}</h2>
      {lead ? <p className="mt-4 max-w-xl leading-relaxed text-muted-foreground">{lead}</p> : null}
      {children}
    </Reveal>
  );
}

/** One joined panel with hairline dividers instead of a pile of identical boxes. */
export function ItemGrid({ items, columns = 2 }: { items: readonly Item[]; columns?: 2 | 3 }) {
  return (
    <ul
      className={cn(
        "grid gap-px overflow-hidden rounded-3xl border bg-border",
        columns === 3 ? "sm:grid-cols-2 lg:grid-cols-3" : "sm:grid-cols-2",
        // An odd last item spans the row so no empty cell shows the divider colour.
        columns === 2 && "[&>li:last-child:nth-child(odd)]:sm:col-span-2",
      )}
    >
      {items.map((i, n) => {
        const Icon = i.icon ?? CheckIcon;
        return (
          <Reveal as="li" key={i.title} delay={(n % 3) * 90} className="bg-card">
            <article className="group h-full p-6 transition-colors duration-300 hover:bg-accent/50 sm:p-7">
              <div className="flex items-center gap-3">
                <span className="grid size-9 shrink-0 place-items-center rounded-full bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                  <Icon className="size-4" />
                </span>
                <h3 className="font-semibold tracking-tight">{i.title}</h3>
              </div>
              <p className="mt-3 text-sm leading-relaxed text-muted-foreground">{i.body}</p>
            </article>
          </Reveal>
        );
      })}
    </ul>
  );
}
