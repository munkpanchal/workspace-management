import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { ItemGrid, Section, type Item } from "@/components/public/Section";

const highlights: readonly Item[] = [
  {
    title: "GST invoices that add up",
    body: "Drafts, numbered issue and void. CGST and SGST for in-state clients, IGST for the rest, computed on the server in whole paise.",
  },
  {
    title: "Payments with TDS",
    body: "Record what the client paid and what they withheld. Allocate across invoices and keep credit notes against the right client.",
  },
  {
    title: "Retainers on autopilot",
    body: "Monthly retainers create their own draft invoices on the billing day. Missed months are caught up, capped, and land in a review inbox.",
  },
  {
    title: "Know who owes you",
    body: "Client balances and an aging report show what is overdue, and by how long, before it becomes a chase.",
  },
  {
    title: "Margins per project",
    body: "Log project costs against billed revenue to see the margin on each project and the monthly recurring revenue from retainers.",
  },
  {
    title: "Your team, with limits",
    body: "Owner, admin, finance, project manager and viewer roles. Margins, payments and exports stay with the people who need them.",
  },
];

const steps: readonly Item[] = [
  { title: "1. Set up your organization", body: "Sign up, then add your state, invoice prefix, logo, brand colour and contact footer." },
  { title: "2. Add clients and projects", body: "Store GSTIN, state and a default TDS rate once. Contacts and projects hang off each client." },
  { title: "3. Bill and get paid", body: "Issue invoices as branded PDFs, email them, record payments and watch receivables clear." },
];

export const Route = createFileRoute("/_public/")({
  head: () => ({ meta: [{ title: "Agency: GST billing and receivables for agencies" }] }),
  component: Home,
});

function Home() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-4 py-20">
        <h1 className="max-w-3xl text-4xl font-semibold tracking-tight sm:text-5xl">
          Invoices, TDS and receivables for your agency, in one place.
        </h1>
        <p className="mt-4 max-w-2xl text-lg text-muted-foreground">
          Agency is the finance back office for Indian agencies and studios: clients, projects, GST invoices, retainers, payments with TDS,
          and reports that show who owes you and what each project earns.
        </p>
        <div className="mt-8 flex flex-wrap gap-3">
          <Button asChild size="lg">
            <Link to="/signup">Create your organization</Link>
          </Button>
          <Button asChild variant="outline" size="lg">
            <Link to="/features">See all features</Link>
          </Button>
        </div>
      </section>
      <Section title="What it does" intro="Everything an agency needs between a signed scope and money in the bank.">
        <ItemGrid items={highlights} />
      </Section>
      <Section title="How it works">
        <ItemGrid items={steps} />
      </Section>
      <Section title="Each organization is walled off" intro="Your data is isolated at the database, not just in the app.">
        <Button asChild variant="outline">
          <Link to="/security">How we protect your data</Link>
        </Button>
      </Section>
    </>
  );
}
