import { Link, Outlet, useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { logout } from "@/features/auth/mutations";
import { can, canManageMembers, ROLE_LABELS, type Role } from "@/lib/permissions";

interface Props {
  orgId: string;
  orgName: string;
  role: Role;
  userName: string;
}

export function AppShell({ orgId, orgName, role, userName }: Props) {
  const navigate = useNavigate();
  const link = "text-sm text-muted-foreground hover:text-foreground [&.active]:font-medium [&.active]:text-foreground";
  return (
    <div className="min-h-screen">
      <header className="border-b">
        <div className="mx-auto flex max-w-6xl items-center gap-6 px-4 py-3">
          <Link to="/orgs/$orgId" params={{ orgId }} className="font-semibold">
            {orgName}
          </Link>
          <nav aria-label="Main" className="flex gap-4">
            <Link to="/orgs/$orgId/clients" params={{ orgId }} className={link}>
              Clients
            </Link>
            <Link to="/orgs/$orgId/projects" params={{ orgId }} className={link}>
              Projects
            </Link>
            <Link to="/orgs/$orgId/invoices" params={{ orgId }} className={link}>
              Invoices
            </Link>
            <Link to="/orgs/$orgId/retainers" params={{ orgId }} className={link}>
              Retainers
            </Link>
            {can(role, "payment:read") ? (
              <Link to="/orgs/$orgId/payments" params={{ orgId }} className={link}>
                Payments
              </Link>
            ) : null}
            {can(role, "report:read") ? (
              <Link to="/orgs/$orgId/receivables" params={{ orgId }} className={link}>
                Receivables
              </Link>
            ) : null}
            {can(role, "report:read") ? (
              <Link to="/orgs/$orgId/reports" params={{ orgId }} className={link}>
                Reports
              </Link>
            ) : null}
            <Link to="/orgs/$orgId/settings" params={{ orgId }} className={link}>
              Settings
            </Link>
            {canManageMembers(role) ? (
              <Link to="/orgs/$orgId/team" params={{ orgId }} className={link}>
                Team
              </Link>
            ) : null}
            {can(role, "audit:read") ? (
              <Link to="/orgs/$orgId/audit" params={{ orgId }} className={link}>
                Audit log
              </Link>
            ) : null}
          </nav>
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="text-muted-foreground">
              {userName} ({ROLE_LABELS[role]})
            </span>
            <Link to="/orgs" className={link}>
              Switch organization
            </Link>
            <Button
              variant="outline"
              size="sm"
              onClick={() => {
                void logout().then(() => navigate({ to: "/login" }));
              }}
            >
              Log out
            </Button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  );
}
