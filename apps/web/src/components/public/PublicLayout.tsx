import { Link, Outlet } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

const link = "text-sm text-muted-foreground hover:text-foreground [&.active]:font-medium [&.active]:text-foreground";

export function PublicLayout() {
  return (
    <div className="flex min-h-screen flex-col">
      <header className="border-b">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <Link to="/" className="font-semibold">
            Agency
          </Link>
          <nav aria-label="Site" className="flex gap-4">
            <Link to="/features" className={link}>
              Features
            </Link>
            <Link to="/security" className={link}>
              Security
            </Link>
          </nav>
          <div className="ml-auto flex items-center gap-2">
            <Button asChild variant="ghost" size="sm">
              <Link to="/login">Sign in</Link>
            </Button>
            <Button asChild size="sm">
              <Link to="/signup">Create organization</Link>
            </Button>
          </div>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="border-t">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-4 py-6 text-sm text-muted-foreground">
          <span>Agency: billing and receivables for Indian agencies.</span>
          <nav aria-label="Footer" className="ml-auto flex gap-4">
            <Link to="/features" className={link}>
              Features
            </Link>
            <Link to="/security" className={link}>
              Security
            </Link>
            <Link to="/login" className={link}>
              Sign in
            </Link>
          </nav>
        </div>
      </footer>
    </div>
  );
}
