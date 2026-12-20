import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { ItemGrid, Section, type Item } from "@/components/public/Section";

const groups: readonly { title: string; intro: string; items: readonly Item[] }[] = [
  {
    title: "Clients and projects",
    intro: "One record per client, with everything billed and owed visible from it.",
    items: [
      { title: "Client hub", body: "GSTIN, state, default TDS section and rate, plus contacts, invoices and balance in one view." },
      { title: "Projects", body: "Group work under a client, then track costs against it to see the real margin." },
    ],
  },
  {
    title: "Invoicing",
    intro: "From draft to issued PDF without a spreadsheet.",
    items: [
      { title: "Live GST preview", body: "The editor shows CGST, SGST or IGST as you type. The server recomputes the final figures when you save and issue." },
      { title: "Numbered issue and void", body: "Per-organization numbering with your prefix. Issued invoices are locked; mistakes are voided, not edited." },
      { title: "Branded PDFs", body: "Your logo, brand colour and contact footer, with an invoice preview in settings before anything goes out." },
      { title: "Email delivery", body: "Send the issued invoice to the client from the app." },
    ],
  },
  {
    title: "Payments and receivables",
    intro: "Match money in to invoices, including what the client withheld.",
    items: [
      { title: "TDS-aware payments", body: "Record the amount received and the TDS deducted, then allocate across one or more invoices." },
      { title: "Credit notes", body: "Issue credit notes and apply them so client balances stay correct." },
      { title: "Balances and aging", body: "See each client's balance and an aging report of what is overdue and for how long." },
      { title: "Safe retries", body: "Payment submissions are idempotent, so a double click or a flaky connection cannot record the same payment twice." },
    ],
  },
  {
    title: "Retainers",
    intro: "Recurring work billed on schedule.",
    items: [
      { title: "Monthly billing", body: "Set the amount, GST rate, SAC code and billing day. A background task creates each month's draft." },
      { title: "Auto-issue or review", body: "Issue automatically, or collect drafts in a review inbox and approve them yourself." },
      { title: "Missed months", body: "Gaps are detected and backfilled up to a cap, and shown in a panel so nothing is silently skipped." },
      { title: "Pause and resume", body: "Pause a retainer without losing its history." },
    ],
  },
  {
    title: "Reports and exports",
    intro: "Numbers for the monthly review and for your accountant.",
    items: [
      { title: "Revenue and margin", body: "Revenue by period and margin by project, limited to roles that may see them." },
      { title: "Retainer MRR", body: "Monthly recurring revenue from active retainers." },
      { title: "CSV exports", body: "Download tables as CSV, rate-limited per user." },
      { title: "Dashboard", body: "A revenue chart plus recent invoices, payments and projects on the organization home." },
    ],
  },
  {
    title: "Team and accountability",
    intro: "Invite people and give each the access their job needs.",
    items: [
      { title: "Five roles", body: "Owner, admin, finance, project manager and viewer. The API enforces them; the interface only hides what you cannot use." },
      { title: "Invitations", body: "Invite teammates by email address. They join your organization when they accept." },
      { title: "Audit log", body: "A record of who changed what, visible to owners and admins." },
    ],
  },
];

export const Route = createFileRoute("/_public/features")({
  head: () => ({ meta: [{ title: "Features | Agency" }] }),
  component: Features,
});

function Features() {
  return (
    <>
      <section className="mx-auto max-w-6xl px-4 pt-16">
        <h1 className="text-4xl font-semibold tracking-tight">Features</h1>
        <p className="mt-3 max-w-2xl text-lg text-muted-foreground">What Agency does today, from the first client to the last receivable.</p>
      </section>
      {groups.map((g) => (
        <Section key={g.title} title={g.title} intro={g.intro}>
          <ItemGrid items={g.items} />
        </Section>
      ))}
      <section className="mx-auto max-w-6xl px-4 pb-16">
        <Button asChild size="lg">
          <Link to="/signup">Create your organization</Link>
        </Button>
      </section>
    </>
  );
}
