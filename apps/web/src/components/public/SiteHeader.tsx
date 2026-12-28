import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { MenuIcon } from "@workspace/ui/components/icons";
import { Sheet, SheetClose, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@workspace/ui/components/sheet";
import { useEffect, useState } from "react";

import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";

export const NAV = [
  { to: "/features", label: "Features" },
  { to: "/security", label: "Security" },
] as const;

// Active page: darker text plus a small indigo dot under the label.
const link =
  "relative rounded-lg px-3 py-2 text-sm text-muted-foreground transition-colors hover:bg-accent/60 hover:text-foreground [&.active]:font-medium [&.active]:text-foreground [&.active]:after:absolute [&.active]:after:bottom-0.5 [&.active]:after:left-1/2 [&.active]:after:size-1 [&.active]:after:-translate-x-1/2 [&.active]:after:rounded-full [&.active]:after:bg-primary";

export function SiteHeader() {
  // Transparent over the hero, then a blurred bar with a hairline once the page scrolls.
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const onScroll = () => {
      setScrolled(window.scrollY > 8);
    };
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => {
      window.removeEventListener("scroll", onScroll);
    };
  }, []);

  return (
    <header
      data-scrolled={scrolled}
      className="sticky top-0 z-30 border-b border-transparent transition-[background-color,border-color,backdrop-filter] duration-300 data-[scrolled=true]:border-border data-[scrolled=true]:bg-background/80 data-[scrolled=true]:backdrop-blur-xl"
    >
      <div className="mx-auto flex h-16 max-w-6xl items-center px-4">
        <Link to="/" aria-label="Apna Lekha Jokha home" className="rounded-md">
          <Logo />
        </Link>

        <nav aria-label="Site" className="ml-10 hidden items-center gap-1 sm:flex">
          {NAV.map((n) => (
            <Link key={n.to} to={n.to} className={link}>
              {n.label}
            </Link>
          ))}
        </nav>

        <div className="ml-auto flex items-center gap-1">
          <ThemeToggle />
          <Button asChild variant="ghost" size="sm" className="hidden sm:inline-flex">
            <Link to="/login">Sign in</Link>
          </Button>
          <Button asChild size="sm" arrow className="ml-1 hidden sm:inline-flex">
            <Link to="/signup">Get started</Link>
          </Button>

          <Sheet>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon-sm" className="sm:hidden" aria-label="Open menu">
                <MenuIcon />
              </Button>
            </SheetTrigger>
            <SheetContent side="right" className="w-full gap-0 p-0 sm:max-w-sm">
              <SheetTitle className="sr-only">Menu</SheetTitle>
              <SheetDescription className="sr-only">Site pages and sign in</SheetDescription>
              <div className="px-6 pt-6">
                <Logo />
              </div>
              <nav aria-label="Menu" className="mt-10 flex flex-col px-4">
                {[{ to: "/", label: "Home" }, ...NAV].map((n) => (
                  <SheetClose key={n.to} asChild>
                    <Link
                      to={n.to}
                      activeOptions={{ exact: n.to === "/" }}
                      className="rounded-xl px-3 py-3.5 text-2xl font-semibold tracking-tight text-muted-foreground transition-colors [&.active]:text-foreground"
                    >
                      {n.label}
                    </Link>
                  </SheetClose>
                ))}
              </nav>
              <div className="mt-auto flex flex-col gap-2 border-t p-6">
                <SheetClose asChild>
                  <Button asChild size="lg" arrow>
                    <Link to="/signup">Get started</Link>
                  </Button>
                </SheetClose>
                <SheetClose asChild>
                  <Button asChild variant="outline" size="lg">
                    <Link to="/login">Sign in</Link>
                  </Button>
                </SheetClose>
              </div>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
