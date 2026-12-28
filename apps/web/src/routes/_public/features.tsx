import { createFileRoute } from "@tanstack/react-router";
import { BarChart3Icon, BriefcaseIcon, CreditCardIcon, FileTextIcon, RepeatIcon, UsersIcon } from "@workspace/ui/components/icons";
import type { ComponentType, CSSProperties } from "react";

import { PageHero } from "@/components/public/PageHero";
import { ItemGrid, type Item } from "@/components/public/Section";
import { Reveal } from "@/components/public/home/Reveal";
import { Cta } from "@/components/public/home/Sections";
import { pageHead } from "@/lib/page-head";

interface Group {
  id: string;
  icon: ComponentType<{ className?: string }>;
  title: string;
  intro: string;
  items: readonly Item[];
}

const groups: readonly Group[] = [
  {
    id: "clients",
    icon: BriefcaseIcon,
    title: "Clients and projects",
    intro: "Where every job starts: who you work for, what you are doing for them and what it costs you.",
    items: [
      { title: "Client hub", body: "GSTIN, PAN, state, payment terms and default TDS, with contacts, projects and balance in one view." },
      { title: "Projects", body: "Track fixed and retainer work under each client, with a status, a budget and dates." },
      { title: "Costs and margin", body: "Log freelancer, vendor and tool costs against a project and see the margin that is left." },
      { title: "Archive", body: "Archive a client you no longer work with. Their projects and invoices stay on record." },
    ],
  },
  {
    id: "invoicing",
    icon: FileTextIcon,
    title: "Invoicing",
    intro: "From draft to issued PDF, with no spreadsheet in between.",
    items: [
      { title: "Live GST preview", body: "The editor shows CGST, SGST or IGST as you type. The server recomputes the final figures when you save and issue." },
      { title: "Numbered, then locked", body: "Numbers follow your prefix and restart each financial year. An issued invoice cannot be edited, only voided with a reason or credited." },
      { title: "Branded PDFs", body: "Your logo, brand colour, bank details and signatory on every invoice, with a preview before anything goes out." },
      { title: "Email delivery", body: "Send the issued invoice to the client without leaving the app." },
    ],
  },
  {
    id: "payments",
    icon: CreditCardIcon,
    title: "Payments and receivables",
    intro: "Match the money you receive to the invoices it settles, including what the client withheld.",
    items: [
      { title: "TDS-aware payments", body: "TDS is suggested on the taxable value at the client's default rate. Adjust it, then allocate the payment across one or more invoices." },
      { title: "Credit notes", body: "Raise a credit note against an issued invoice. Its GST is split the same way, and the balance updates." },
      { title: "Balances and aging", body: "See each client's balance, and what is overdue by up to 30, 60, 90 or more days." },
      { title: "Safe retries", body: "A double click or a flaky connection cannot record the same payment twice." },
    ],
  },
  {
    id: "retainers",
    icon: RepeatIcon,
    title: "Retainers",
    intro: "Recurring work, billed on schedule without anyone having to remember.",
    items: [
      { title: "Monthly billing", body: "Set the amount, GST rate, SAC code and billing day. Each month's draft is created for you." },
      { title: "Auto-issue or review", body: "Issue automatically, or collect drafts in a review inbox and approve them yourself." },
      { title: "Missed months", body: "The latest three missed months are drafted for you. Older ones are listed, so you decide whether to bill or skip them." },
      { title: "Pause, resume, end", body: "Pause a retainer, pick it up later or end it. Its billing history stays intact." },
    ],
  },
  {
    id: "reports",
    icon: BarChart3Icon,
    title: "Reports and exports",
    intro: "How the company is doing, for your monthly review and for your accountant.",
    items: [
      { title: "Company dashboard", body: "Outstanding, overdue, this month's revenue and retainer income, with top clients, project margins and recent payments." },
      { title: "Revenue and margin", body: "Revenue by client and month, after credit notes and without GST. Margin by project, from the costs you log." },
      { title: "Retainer MRR", body: "Monthly recurring revenue from your active retainers." },
      { title: "CSV exports", body: "Download invoices, payments and clients as CSV, ready for a spreadsheet or your accountant." },
    ],
  },
  {
    id: "team",
    icon: UsersIcon,
    title: "Team and accountability",
    intro: "Bring the whole company in, and give each person the access their job needs.",
    items: [
      { title: "Five roles", body: "Owner, admin, finance, project manager and viewer. The server enforces them. The interface only hides what you cannot use." },
      { title: "Invitations", body: "Choose a role and share a private invitation link. It works once and expires after 7 days." },
      { title: "Audit log", body: "Who changed invoices, payments, projects, retainers, settings and team access, and when. Visible to owners and admins." },
    ],
  },
];

export const Route = createFileRoute("/_public/features")({
  head: () =>
    pageHead({
      title: "Features | Apna Lekha Jokha",
      description: "Clients, projects, GST invoicing, payments with TDS, retainers, reports and team access: every part of an Indian service company in one workspace.",
      path: "/features",
    }),
  component: Features,
});

/** The six areas at a glance; each tile jumps to its section. Decorative duplicate of the chips, so hidden from assistive tech. */
function Overview() {
  return (
    <Reveal className="mx-auto w-full max-w-md">
      <div aria-hidden="true" className="grid grid-cols-2 gap-3 rounded-3xl border bg-card p-4 shadow-glow">
        {groups.map((g, i) => (
          <a
            key={g.id}
            href={`#${g.id}`}
            tabIndex={-1}
            className="pop group rounded-2xl border bg-background p-4 transition-colors hover:border-primary/40"
            style={{ "--d": `${String(250 + i * 110)}ms` } as CSSProperties}
          >
            <span className="grid size-9 place-items-center rounded-full bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
              <g.icon className="size-4" />
            </span>
            <p className="mt-3 text-sm font-medium">{g.title}</p>
            <p className="mt-0.5 text-xs text-muted-foreground">{g.items.length} capabilities</p>
          </a>
        ))}
      </div>
    </Reveal>
  );
}

function Features() {
  return (
    <>
      <PageHero
        eyebrow="Features"
        title="The whole company, from first client to"
        accent="last rupee collected."
        intro="Six connected areas that share the same records: clients, invoicing, payments, retainers, reports and your team. All of them are live today."
        visual={<Overview />}
      >
        <nav aria-label="On this page" className="flex flex-wrap gap-2">
          {groups.map((g) => (
            <a
              key={g.id}
              href={`#${g.id}`}
              className="rounded-full border bg-card px-4 py-1.5 text-sm text-muted-foreground transition-colors hover:border-primary/40 hover:text-foreground"
            >
              {g.title}
            </a>
          ))}
        </nav>
      </PageHero>

      <div className="mx-auto max-w-6xl space-y-24 px-4 pb-24">
        {groups.map((g, i) => (
          <section key={g.id} id={g.id} className="grid scroll-mt-28 gap-8 lg:grid-cols-[18rem_1fr] lg:gap-14">
            <Reveal className="lg:sticky lg:top-28 lg:self-start">
              <div className="flex items-center gap-3">
                <span className="grid size-12 place-items-center rounded-full bg-foreground text-background">
                  <g.icon className="size-5" />
                </span>
                <span className="text-sm font-medium text-primary tabular">{String(i + 1).padStart(2, "0")} / {String(groups.length).padStart(2, "0")}</span>
              </div>
              <h2 className="mt-5 text-2xl font-semibold tracking-tight sm:text-3xl">{g.title}</h2>
              <p className="mt-3 text-muted-foreground">{g.intro}</p>
            </Reveal>
            <ItemGrid items={g.items} />
          </section>
        ))}
      </div>

      <Cta />
    </>
  );
}
