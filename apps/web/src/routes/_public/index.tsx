import { createFileRoute, Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Fragment, type CSSProperties } from "react";

import { Bento } from "@/components/public/home/Bento";
import { HeroPreview } from "@/components/public/home/HeroPreview";
import { SectionHead } from "@/components/public/Section";
import { Audience, Compare, Cta, Facts, Faq, NameStory, Steps, Ticker } from "@/components/public/home/Sections";
import { pageHead } from "@/lib/page-head";

export const Route = createFileRoute("/_public/")({
  head: () =>
    pageHead({
      title: "Apna Lekha Jokha: run your whole company from books that add up",
      description:
        "One workspace for Indian service companies: clients, projects, GST invoices, retainers, payments with TDS, receivables, margins and team access.",
      path: "/",
    }),
  component: Home,
});

const headline = ["Run", "your", "whole", "company", "from", "books", "that"];

function Home() {
  return (
    <>
      <section className="relative isolate overflow-hidden">
        <div className="mx-auto grid max-w-6xl items-center gap-16 px-4 py-20 lg:grid-cols-[1.05fr_0.95fr] lg:py-28">
          <div>
            <span className="word-in inline-flex items-center gap-2 rounded-full border bg-card px-3.5 py-1.5 text-xs text-muted-foreground">
              <span className="size-1.5 rounded-full bg-success" />
              Built for Indian service companies
            </span>
            <h1 className="mt-7 text-5xl leading-[1.04] font-semibold tracking-tight sm:text-7xl">
              {headline.map((w, i) => (
                <Fragment key={w}>
                  <span className="word-in" style={{ "--d": `${String(150 + i * 90)}ms` } as CSSProperties}>
                    {w}
                  </span>{" "}
                </Fragment>
              ))}
              <span className="word-in text-primary" style={{ "--d": "900ms" } as CSSProperties}>
                add up.
              </span>
            </h1>
            <p className="word-in mt-7 max-w-xl text-lg leading-relaxed text-muted-foreground" style={{ "--d": "1050ms" } as CSSProperties}>
              Clients, projects, GST invoices, retainers, payments and reports, in one workspace your whole team shares. You always know who owes you, what
              each project earns and where the company stands.
            </p>
            <div className="word-in mt-9 flex flex-wrap gap-3" style={{ "--d": "1200ms" } as CSSProperties}>
              <Button asChild size="lg" arrow>
                <Link to="/signup">Start your own Lekha Jokha</Link>
              </Button>
              <Button asChild variant="outline" size="lg">
                <Link to="/features">See everything it does</Link>
              </Button>
            </div>
          </div>
          <HeroPreview />
        </div>
      </section>

      <Ticker />

      <section className="mx-auto max-w-6xl px-4 py-24">
        <SectionHead
          eyebrow="One workspace"
          title="Every part of the business, on one account."
          lead="A client becomes a project, a project becomes an invoice, an invoice becomes a payment. Each step builds on the one before. Figures in the pictures are illustrative."
        />
        <div className="mt-12">
          <Bento />
        </div>
      </section>

      <Compare />
      <Steps />
      <Facts />
      <Audience />
      <NameStory />
      <Faq />
      <Cta />
    </>
  );
}
