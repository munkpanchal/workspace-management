import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { CheckIcon, EyeIcon, FolderKanbanIcon, LayoutDashboardIcon, WalletIcon, XIcon } from "@workspace/ui/components/icons";
import type { CSSProperties } from "react";

import { SectionHead } from "../Section";
import { Reveal } from "./Reveal";

const ticker = ["Clients", "Projects", "Project costs", "GST invoices", "Branded PDFs", "Credit notes", "Retainers", "Payments", "TDS", "Receivables", "Margins", "Revenue reports", "Team roles", "Audit log"];

/** Slow, endless strip of capabilities. The second copy is hidden from assistive tech. */
export function Ticker() {
  const items = (hidden: boolean) => (
    <ul aria-hidden={hidden} className="flex shrink-0 items-center gap-3 pr-3">
      {ticker.map((t) => (
        <li key={t} className="rounded-full border bg-card px-5 py-2 text-sm text-muted-foreground">
          {t}
        </li>
      ))}
    </ul>
  );
  return (
    <div className="marquee overflow-hidden border-y bg-muted/30 py-5" aria-label="What Apna Lekha Jokha handles">
      <div className="marquee-track flex w-max">
        {items(false)}
        {items(true)}
      </div>
    </div>
  );
}

const steps = [
  { n: "01", title: "Set up your company", body: "Add your GSTIN, state, invoice prefix, logo and brand colour. Invite your team and give each person the role their job needs." },
  { n: "02", title: "Bring in clients and work", body: "Enter a client's GSTIN, state and default TDS rate once, and billing picks them up. Add the projects and retainers you run for them." },
  { n: "03", title: "Bill, collect and review", body: "Issue a branded PDF, email it and record the payment with its TDS. Balances, revenue and margins follow from what you entered." },
];

export function Steps() {
  return (
    <section className="mx-auto max-w-6xl px-4 py-20">
      <SectionHead eyebrow="How it works" title="Three steps to a company that runs on one set of books." />
      <ol className="mt-12 grid gap-px overflow-hidden rounded-3xl border bg-border md:grid-cols-3">
        {steps.map((s, i) => (
          <Reveal as="li" key={s.n} delay={i * 120} className="bg-card">
            <div className="group relative h-full overflow-hidden p-8 transition-colors duration-300 hover:bg-accent/50">
              <span aria-hidden="true" className="pointer-events-none absolute -top-4 right-4 text-8xl font-semibold tracking-tighter text-primary/10 select-none">
                {s.n}
              </span>
              <span className="relative grid size-10 place-items-center rounded-full bg-foreground text-sm font-semibold text-background">{i + 1}</span>
              <h3 className="relative mt-8 text-lg font-semibold tracking-tight">{s.title}</h3>
              <p className="relative mt-2 text-sm leading-relaxed text-muted-foreground">{s.body}</p>
            </div>
          </Reveal>
        ))}
      </ol>
    </section>
  );
}

const audiences = [
  {
    icon: LayoutDashboardIcon,
    title: "Owners and admins",
    body: "See what is outstanding, what is overdue, this month's revenue and retainer income on one dashboard. Manage the team, the settings and the audit log.",
  },
  { icon: WalletIcon, title: "Finance", body: "Run invoices, credit notes, retainers, payments and TDS, with costs, margins, aging and exports alongside." },
  { icon: FolderKanbanIcon, title: "Project managers", body: "Manage clients and projects, and look up their invoices and retainers. Payments, costs and margins stay out of view." },
  { icon: EyeIcon, title: "Viewers", body: "Look up clients, projects, invoices and retainers without being able to change them." },
];

export function Audience() {
  return (
    <section className="mx-auto grid max-w-6xl gap-12 px-4 py-20 lg:grid-cols-[0.8fr_1.2fr] lg:gap-16">
      <SectionHead eyebrow="For the whole team" title="One company. The right view for each person." lead="Everyone works from the same records. What each person can open or change depends on their role." />
      <ul className="divide-y rounded-3xl border bg-card">
        {audiences.map((a, i) => (
          <Reveal as="li" key={a.title} delay={i * 100}>
            <div className="group flex gap-5 p-6 transition-colors hover:bg-accent/50 sm:p-7">
              <span className="grid size-11 shrink-0 place-items-center rounded-full bg-primary/10 text-primary transition-colors group-hover:bg-primary group-hover:text-primary-foreground">
                <a.icon className="size-5" />
              </span>
              <div>
                <h3 className="text-lg font-semibold tracking-tight">{a.title}</h3>
                <p className="mt-1.5 text-sm leading-relaxed text-muted-foreground">{a.body}</p>
              </div>
            </div>
          </Reveal>
        ))}
      </ul>
    </section>
  );
}

/** The logo mark, drawn stroke by stroke: four bars, then the slash that closes the count. Decorative. */
function Tally() {
  return (
    <div aria-hidden="true" className="relative mx-auto grid size-44 shrink-0 place-items-center rounded-[2.5rem] bg-primary shadow-glow sm:size-52">
      <div className="relative h-24 w-28 sm:h-28 sm:w-32">
        <div className="absolute inset-0 flex items-stretch justify-between">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="grow-y w-3.5 rounded-full bg-white sm:w-4" style={{ "--d": `${String(200 + i * 160)}ms` } as CSSProperties} />
          ))}
        </div>
        <div className="absolute top-1/2 -right-4 -left-4 h-3.5 -translate-y-1/2 -rotate-[24deg] sm:h-4">
          <div className="grow-x h-full rounded-full bg-[#FBBF24]" style={{ "--d": "900ms" } as CSSProperties}>
          </div>
        </div>
      </div>
    </div>
  );
}

export function NameStory() {
  return (
    <Reveal as="section" className="mx-auto max-w-6xl px-4 py-20">
      <div className="relative isolate overflow-hidden rounded-3xl border bg-card p-8 sm:p-12 md:grid md:grid-cols-[auto_1fr] md:items-center md:gap-14">
        <div aria-hidden="true" className="pointer-events-none absolute -top-24 -left-24 -z-10 size-96 rounded-full bg-primary/10 blur-3xl" />
        <Tally />
        <div className="mt-8 md:mt-0 md:border-l md:pl-14">
          <p lang="hi" className="text-4xl font-semibold tracking-tight text-primary sm:text-6xl">
            अपना लेखा-जोखा
          </p>
          <h2 className="mt-4 text-2xl font-semibold tracking-tight sm:text-3xl">Your company's account, in your own hands.</h2>
          <p className="mt-3 max-w-2xl leading-relaxed text-muted-foreground">
            In Hindi, <em>apna</em> means your own and <em>lekha-jokha</em> a complete accounting: <em>lekha</em> is the record, <em>jokha</em> the reckoning. The product does
            that job for the whole company. Each client, project, invoice and payment is written down once, and every report is drawn from those same records. The mark is the oldest way of keeping an account: four strokes, then a slash through them to close the count.
          </p>
        </div>
      </div>
    </Reveal>
  );
}

export function Cta() {
  return (
    <section className="mx-auto max-w-6xl px-4 pb-24">
      <Reveal className="relative overflow-hidden rounded-[2rem] bg-[oklch(0.36_0.16_277)] px-8 py-16 text-center text-white sm:px-16 sm:py-20">
        <div aria-hidden="true" className="ring-spin pointer-events-none absolute top-1/2 left-1/2 size-[44rem] -translate-x-1/2 -translate-y-1/2 rounded-full border border-dashed border-white/15" />
        <div aria-hidden="true" className="pointer-events-none absolute top-1/2 left-1/2 size-[30rem] -translate-x-1/2 -translate-y-1/2 rounded-full border border-white/10" />
        <h2 className="relative mx-auto max-w-2xl text-3xl font-semibold tracking-tight sm:text-5xl">Your whole company, adding up.</h2>
        <p className="relative mx-auto mt-5 max-w-xl text-lg text-white/70">
          Create your organization, add your first client and issue your first GST invoice. Your team can join whenever you are ready.
        </p>
        <div className="relative mt-9 flex flex-wrap justify-center gap-3">
          <Button asChild size="lg" arrow className="bg-white text-[oklch(0.2_0.05_277)] hover:bg-white/90">
            <Link to="/signup">Start your own Lekha Jokha</Link>
          </Button>
          <Button asChild size="lg" variant="ghost" className="text-white hover:bg-white/10 hover:text-white">
            <Link to="/security">See how we protect your data</Link>
          </Button>
        </div>
      </Reveal>
    </section>
  );
}

const facts = [
  { v: "3", l: "GST components, picked from the place of supply: CGST, SGST or IGST" },
  { v: "5", l: "roles, enforced by the API and not only hidden in the interface" },
  { v: "1x", l: "A payment is recorded once, even after a double click or a retry" },
  { v: "Nightly", l: "encrypted, versioned database backups, with restores rehearsed" },
];

export function Facts() {
  return (
    <Reveal as="section" className="mx-auto max-w-6xl px-4 py-12">
      <dl className="grid gap-px overflow-hidden rounded-3xl border bg-border sm:grid-cols-2 lg:grid-cols-4">
        {facts.map((f) => (
          <div key={f.v} className="bg-card p-7">
            <dt className="text-4xl font-semibold tracking-tight text-primary">{f.v}</dt>
            <dd className="mt-3 text-sm leading-relaxed text-muted-foreground">{f.l}</dd>
          </div>
        ))}
      </dl>
    </Reveal>
  );
}

const before = [
  "Client details spread across chats, emails and sheets",
  "Invoices in a spreadsheet, numbered by hand",
  "TDS worked out after the money lands",
  "Retainers billed when someone remembers",
  "Margin known at year end, if at all",
  "Everyone can see everything",
];
const after = [
  "One record per client, with contacts, projects and balance",
  "Invoices numbered in order and locked once issued",
  "TDS suggested and recorded with each payment",
  "Retainer drafts created on the billing day",
  "Margin per project as costs are logged",
  "Five roles, enforced on the server",
];

export function Compare() {
  return (
    <Reveal as="section" className="mx-auto max-w-6xl px-4 py-20">
      <h2 className="max-w-2xl text-3xl font-semibold tracking-tight sm:text-4xl">Stop piecing your company together.</h2>
      <div className="mt-10 grid gap-5 md:grid-cols-2">
        <div className="rounded-3xl border bg-muted/30 p-7">
          <p className="text-sm font-medium text-muted-foreground">The usual way</p>
          <ul className="mt-5 space-y-3.5">
            {before.map((t) => (
              <li key={t} className="flex items-start gap-3 text-muted-foreground">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-destructive/10 text-destructive">
                  <XIcon className="size-3" />
                </span>
                {t}
              </li>
            ))}
          </ul>
        </div>
        <div className="rounded-3xl border border-primary/30 bg-card p-7 shadow-glow">
          <p className="text-sm font-medium text-primary">With Apna Lekha Jokha</p>
          <ul className="mt-5 space-y-3.5">
            {after.map((t) => (
              <li key={t} className="flex items-start gap-3">
                <span className="mt-0.5 grid size-5 shrink-0 place-items-center rounded-full bg-success/15 text-success">
                  <CheckIcon className="size-3" />
                </span>
                {t}
              </li>
            ))}
          </ul>
        </div>
      </div>
    </Reveal>
  );
}

const faqs = [
  {
    q: "What can I run on it?",
    a: "Clients and contacts, projects and their costs, GST invoices, credit notes, monthly retainers, payments with TDS, receivables, and revenue and margin reports. Your whole team works in the same place, each with their own level of access.",
  },
  {
    q: "Which companies is it for?",
    a: "Indian service companies that bill clients for their work: agencies, studios, consultancies and similar firms, whether they charge by project, by monthly retainer or both.",
  },
  {
    q: "Does it replace my accountant or accounting software?",
    a: "No. It runs the path from client to collected payment. It does not file GST returns, run payroll or keep a general ledger. You can export invoices, payments and clients as CSV for your accountant.",
  },
  {
    q: "How does it handle GST?",
    a: "The place of supply is filled in from the client's state, and you can change it. If it matches your own state, the invoice gets CGST and SGST. Otherwise it gets IGST. The editor previews the tax as you type, and the server recomputes every figure in whole paise when you save and issue.",
  },
  {
    q: "How is TDS handled?",
    a: "Store a default TDS section and rate on each client. When you record a payment, the TDS is suggested from the taxable value, without GST. Adjust it if needed, then allocate the payment across one or more invoices.",
  },
  {
    q: "Can I change an invoice after issuing it?",
    a: "No. Issued invoices are locked so the record stays honest. If nothing has been paid or credited, void it and issue a new one. Otherwise, raise a credit note against what is still owed.",
  },
  {
    q: "Do retainers need manual work?",
    a: "Very little. A draft is created on each billing day, and you choose whether it is issued automatically or waits in a review inbox. If months were missed, the latest three are drafted for you and older ones are listed to bill or skip.",
  },
  {
    q: "Is my data separate from other companies?",
    a: "Yes. Postgres row-level security is forced on the tables that hold your data, so each organization can only read its own rows.",
  },
];

export function Faq() {
  return (
    <Reveal as="section" className="mx-auto max-w-3xl px-4 py-20">
      <h2 className="text-3xl font-semibold tracking-tight sm:text-4xl">Questions, answered.</h2>
      <div className="mt-8 divide-y rounded-3xl border bg-card">
        {faqs.map((f) => (
          <details key={f.q} className="group px-6 py-5">
            <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium [&::-webkit-details-marker]:hidden">
              {f.q}
              <span aria-hidden="true" className="grid size-7 shrink-0 place-items-center rounded-full bg-primary/10 text-lg leading-none text-primary transition-transform group-open:rotate-45">
                +
              </span>
            </summary>
            <p className="mt-3 max-w-2xl text-sm leading-relaxed text-muted-foreground">{f.a}</p>
          </details>
        ))}
      </div>
    </Reveal>
  );
}
