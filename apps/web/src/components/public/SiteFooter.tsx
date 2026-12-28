import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { Logo } from "@/components/Logo";

const linkClass = "text-sm text-muted-foreground transition-colors hover:text-foreground";

const columns = [
  {
    title: "Product",
    links: [
      { label: "All features", to: "/features" },
      { label: "Clients and projects", to: "/features", hash: "clients" },
      { label: "Invoicing", to: "/features", hash: "invoicing" },
      { label: "Payments and receivables", to: "/features", hash: "payments" },
      { label: "Retainers", to: "/features", hash: "retainers" },
      { label: "Reports and exports", to: "/features", hash: "reports" },
    ],
  },
  {
    title: "Trust",
    links: [
      { label: "Security", to: "/security" },
      { label: "Team and accountability", to: "/features", hash: "team" },
    ],
  },
  {
    title: "Account",
    links: [
      { label: "Sign in", to: "/login" },
      { label: "Create organization", to: "/signup" },
    ],
  },
] as const;

export function SiteFooter() {
  return (
    <footer className="border-t bg-card/50">
      <div className="mx-auto grid max-w-6xl gap-12 px-4 py-14 md:grid-cols-[1.5fr_repeat(3,1fr)]">
        <div>
          <Logo />
          <p lang="hi" className="mt-3 text-sm font-medium text-foreground/80">
            अपना हिसाब, अपने हाथ में
          </p>
          <p className="mt-3 max-w-xs text-sm leading-relaxed text-muted-foreground">
            Clients, projects, GST invoices, retainers, payments and reports, in one workspace for the whole company.
          </p>
          <Button asChild size="sm" arrow className="mt-6">
            <Link to="/signup">Create your organization</Link>
          </Button>
        </div>
        {columns.map((c) => (
          <nav key={c.title} aria-label={c.title}>
            <p className="text-sm font-semibold">{c.title}</p>
            <ul className="mt-4 space-y-3">
              {c.links.map((l) => (
                <li key={l.label}>
                  <Link to={l.to} hash={"hash" in l ? l.hash : undefined} className={linkClass}>
                    {l.label}
                  </Link>
                </li>
              ))}
            </ul>
          </nav>
        ))}
      </div>
      <div className="border-t">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-x-6 gap-y-2 px-4 py-6 text-sm text-muted-foreground">
          <span>© 2026 Apna Lekha Jokha. All rights reserved.</span>
          <span className="sm:ml-auto">Your own books, adding up.</span>
        </div>
      </div>
    </footer>
  );
}
