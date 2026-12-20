import type { ReactNode } from "react";

export function Section({ title, intro, children }: { title: string; intro?: string; children: ReactNode }) {
  return (
    <section className="mx-auto max-w-6xl px-4 py-12">
      <h2 className="text-2xl font-semibold tracking-tight">{title}</h2>
      {intro ? <p className="mt-2 max-w-2xl text-muted-foreground">{intro}</p> : null}
      <div className="mt-8">{children}</div>
    </section>
  );
}

export interface Item {
  title: string;
  body: string;
}

export function ItemGrid({ items }: { items: readonly Item[] }) {
  return (
    <ul className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
      {items.map((i) => (
        <li key={i.title} className="rounded-lg border p-5">
          <h3 className="font-medium">{i.title}</h3>
          <p className="mt-2 text-sm text-muted-foreground">{i.body}</p>
        </li>
      ))}
    </ul>
  );
}
