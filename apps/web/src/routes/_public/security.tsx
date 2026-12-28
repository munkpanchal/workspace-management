import { createFileRoute } from "@tanstack/react-router";
import { ArchiveIcon, DatabaseIcon, GaugeIcon, KeyRoundIcon, ScrollTextIcon, ShieldCheckIcon, UsersIcon } from "@workspace/ui/components/icons";
import type { CSSProperties } from "react";

import { PageHero } from "@/components/public/PageHero";
import { ItemGrid, SectionHead, type Item } from "@/components/public/Section";
import { Reveal } from "@/components/public/home/Reveal";
import { Cta } from "@/components/public/home/Sections";
import { pageHead } from "@/lib/page-head";

const items: readonly Item[] = [
  {
    icon: DatabaseIcon,
    title: "Isolation in the database",
    body: "Postgres row-level security is forced on the tables that hold your data, so each organization sees only its own rows. Even a faulty query cannot read another organization's records.",
  },
  {
    icon: UsersIcon,
    title: "Permissions on the server",
    body: "The API checks the caller's role on every request. Hiding a button in the interface is a convenience, never the control.",
  },
  {
    icon: KeyRoundIcon,
    title: "Sessions",
    body: "The short-lived access token lives only in browser memory. The refresh token is a cookie that page scripts cannot read.",
  },
  {
    icon: GaugeIcon,
    title: "Rate limits and headers",
    body: "Sign-in, the API and exports are rate limited at the edge and per user. Responses carry strict security headers and no-store caching.",
  },
  {
    icon: ScrollTextIcon,
    title: "Audit trail",
    body: "Changes to invoices, payments, projects, retainers, settings and team access are recorded with who made them. The application can add to the log but not edit or delete from it.",
  },
  {
    icon: ArchiveIcon,
    title: "Backups",
    body: "Nightly database backups go to encrypted, versioned storage with a checksum. Restores are rehearsed into a scratch database.",
  },
];

const path = [
  { icon: GaugeIcon, title: "Edge", body: "Rate limits and strict headers" },
  { icon: UsersIcon, title: "API", body: "Role check on every request" },
  { icon: DatabaseIcon, title: "Postgres", body: "Row-level security per organization" },
  { icon: ScrollTextIcon, title: "Audit log", body: "Append-only record of key changes" },
];

/** Every request passes each layer in turn. Decorative summary of the controls listed below. */
function RequestPath() {
  return (
    <Reveal className="relative mx-auto w-full max-w-md">
      <div aria-hidden="true" className="rounded-3xl border bg-card p-6 shadow-glow">
        <div className="flex items-center gap-3 pb-5">
          <span className="grid size-10 place-items-center rounded-full bg-primary text-primary-foreground">
            <ShieldCheckIcon className="size-5" />
          </span>
          <div>
            <p className="text-sm font-semibold">A request, layer by layer</p>
            <p className="text-xs text-muted-foreground">Each layer can refuse it</p>
          </div>
        </div>
        <ol className="relative space-y-3">
          <div className="absolute top-6 bottom-6 left-[1.4rem] w-px bg-border">
            <div className="grow-y h-full w-full bg-primary" style={{ "--d": "400ms", transformOrigin: "top" } as CSSProperties} />
          </div>
          {path.map((p, i) => (
            <li key={p.title} className="pop relative flex items-center gap-4 rounded-2xl border bg-background p-3" style={{ "--d": `${String(300 + i * 350)}ms` } as CSSProperties}>
              <span className="relative z-10 grid size-11 place-items-center rounded-full border bg-card text-primary">
                <p.icon className="size-4" />
              </span>
              <div>
                <p className="text-sm font-medium">{p.title}</p>
                <p className="text-xs text-muted-foreground">{p.body}</p>
              </div>
              <span className="ml-auto grid size-5 place-items-center rounded-full bg-success/15 text-[10px] text-success">✓</span>
            </li>
          ))}
        </ol>
      </div>
    </Reveal>
  );
}

export const Route = createFileRoute("/_public/security")({
  head: () =>
    pageHead({
      title: "Security | Apna Lekha Jokha",
      description: "How Apna Lekha Jokha keeps company records private: row-level isolation in Postgres, server-side roles, rate limits, an append-only audit log and encrypted backups.",
      path: "/security",
    }),
  component: Security,
});

function Security() {
  return (
    <>
      <PageHero
        eyebrow="Security"
        title="Your company's records should be"
        accent="correct and private."
        intro="When the whole company runs in one place, that place has to be safe. These are the controls, from the edge of the network to each row in the database."
        visual={<RequestPath />}
      />

      <section className="mx-auto max-w-6xl px-4 pb-24">
        <SectionHead eyebrow="Controls" title="Six controls that protect your data" lead="What each one does, in plain terms." />
        <div className="mt-10">
          <ItemGrid items={items} columns={3} />
        </div>
      </section>

      <Cta />
    </>
  );
}
