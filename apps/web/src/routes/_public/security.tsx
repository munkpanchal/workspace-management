import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { ItemGrid, Section, type Item } from "@/components/public/Section";

const items: readonly Item[] = [
  {
    title: "Isolation in the database",
    body: "Every organization's rows are protected by Postgres row-level security, forced on the tables that hold your data. A bug in a query cannot read another organization's records.",
  },
  {
    title: "Permissions on the server",
    body: "Role checks run in the API on every request. Hiding a button in the interface is a convenience, never the control.",
  },
  {
    title: "Sessions",
    body: "The short-lived access token lives only in browser memory. The refresh token is a cookie the page cannot read.",
  },
  {
    title: "Rate limits and headers",
    body: "Sign-in, the API and exports are rate limited at the edge and per user, and responses carry strict security headers and no-store caching.",
  },
  {
    title: "Audit trail",
    body: "Changes are recorded with who made them. The audit table is append-only for the application role.",
  },
  {
    title: "Backups",
    body: "Nightly database backups go to encrypted, versioned storage with a checksum, and restores are rehearsed into a scratch database.",
  },
];

export const Route = createFileRoute("/_public/security")({
  head: () => ({ meta: [{ title: "Security | Agency" }] }),
  component: Security,
});

function Security() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-4 pt-16">
        <h1 className="text-4xl font-semibold tracking-tight">Security</h1>
        <p className="mt-3 max-w-2xl text-lg text-muted-foreground">
          Financial records need to be correct and private. These are the controls in place.
        </p>
      </section>
      <Section title="How your data is protected">
        <ItemGrid items={items} />
      </Section>
      <section className="mx-auto max-w-6xl px-4 pb-16">
        <Button asChild size="lg">
          <Link to="/signup">Create your organization</Link>
        </Button>
      </section>
    </>
  );
}
