import { Link, Outlet, useNavigate } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import {
  ArrowLeftRightIcon,
  BarChart3Icon,
  BriefcaseIcon,
  CreditCardIcon,
  FileTextIcon,
  FolderKanbanIcon,
  LayoutDashboardIcon,
  LogOutIcon,
  MenuIcon,
  RepeatIcon,
  ScrollTextIcon,
  SettingsIcon,
  UsersIcon,
  WalletIcon,
} from "@workspace/ui/components/icons";
import { Sheet, SheetContent, SheetDescription, SheetTitle, SheetTrigger } from "@workspace/ui/components/sheet";
import { cn } from "@workspace/ui/lib/utils";
import { useState, type ComponentType } from "react";

import { Logo } from "@/components/Logo";
import { ThemeToggle } from "@/components/ThemeToggle";
import { logout } from "@/features/auth/mutations";
import { can, canManageMembers, ROLE_LABELS, type Role } from "@/lib/permissions";

interface Props {
  orgId: string;
  orgName: string;
  role: Role;
  userName: string;
}

type To =
  | "/orgs/$orgId"
  | "/orgs/$orgId/clients"
  | "/orgs/$orgId/projects"
  | "/orgs/$orgId/invoices"
  | "/orgs/$orgId/retainers"
  | "/orgs/$orgId/payments"
  | "/orgs/$orgId/receivables"
  | "/orgs/$orgId/reports"
  | "/orgs/$orgId/settings"
  | "/orgs/$orgId/team"
  | "/orgs/$orgId/audit";

interface NavItem {
  to: To;
  label: string;
  icon: ComponentType<{ className?: string }>;
  show: boolean;
  exact?: boolean;
}

// Same visibility rules as before; the backend still enforces every one of them.
function groups(role: Role): { title: string; items: NavItem[] }[] {
  const reports = can(role, "report:read");
  return [
    {
      title: "Workspace",
      items: [
        { to: "/orgs/$orgId", label: "Dashboard", icon: LayoutDashboardIcon, show: true, exact: true },
        { to: "/orgs/$orgId/clients", label: "Clients", icon: BriefcaseIcon, show: true },
        { to: "/orgs/$orgId/projects", label: "Projects", icon: FolderKanbanIcon, show: true },
      ],
    },
    {
      title: "Billing",
      items: [
        { to: "/orgs/$orgId/invoices", label: "Invoices", icon: FileTextIcon, show: true },
        { to: "/orgs/$orgId/retainers", label: "Retainers", icon: RepeatIcon, show: true },
        { to: "/orgs/$orgId/payments", label: "Payments", icon: CreditCardIcon, show: can(role, "payment:read") },
      ],
    },
    {
      title: "Insights",
      items: [
        { to: "/orgs/$orgId/receivables", label: "Receivables", icon: WalletIcon, show: reports },
        { to: "/orgs/$orgId/reports", label: "Reports", icon: BarChart3Icon, show: reports },
      ],
    },
    {
      title: "Admin",
      items: [
        { to: "/orgs/$orgId/settings", label: "Settings", icon: SettingsIcon, show: true },
        { to: "/orgs/$orgId/team", label: "Team", icon: UsersIcon, show: canManageMembers(role) },
        { to: "/orgs/$orgId/audit", label: "Audit log", icon: ScrollTextIcon, show: can(role, "audit:read") },
      ],
    },
  ];
}

function SideNav({ orgId, role, onNavigate }: { orgId: string; role: Role; onNavigate?: () => void }) {
  return (
    <nav aria-label="Main" className="flex-1 space-y-6 overflow-y-auto px-3 py-4">
      {groups(role).map((g) => {
        const items = g.items.filter((i) => i.show);
        if (items.length === 0) return null;
        return (
          <div key={g.title}>
            <p className="px-3 pb-1.5 text-[11px] font-medium tracking-widest text-muted-foreground/70 uppercase">{g.title}</p>
            <ul className="space-y-0.5">
              {items.map(({ to, label, icon: Icon, exact }) => (
                <li key={to}>
                  <Link
                    to={to}
                    params={{ orgId }}
                    activeOptions={{ exact: exact ?? false }}
                    onClick={onNavigate}
                    className={cn(
                      "group relative flex items-center gap-3 rounded-lg px-3 py-2 text-sm text-muted-foreground transition-colors",
                      "hover:bg-accent hover:text-foreground",
                      "[&.active]:bg-primary/10 [&.active]:font-medium [&.active]:text-foreground",
                      "[&.active]:before:absolute [&.active]:before:inset-y-1.5 [&.active]:before:-left-3 [&.active]:before:w-[3px] [&.active]:before:rounded-r-full [&.active]:before:bg-primary",
                    )}
                  >
                    <Icon className="size-4 shrink-0 opacity-80 group-[.active]:text-primary group-[.active]:opacity-100" />
                    {label}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        );
      })}
    </nav>
  );
}

function SidebarHeader({ orgId, orgName, onNavigate }: { orgId: string; orgName: string; onNavigate?: () => void }) {
  return (
    <div className="px-5 pt-5 pb-3">
      <Link to="/orgs/$orgId" params={{ orgId }} onClick={onNavigate} aria-label="Dashboard" className="inline-flex rounded-md">
        <Logo />
      </Link>
      <p className="mt-4 truncate text-xs text-muted-foreground" title={orgName}>
        {orgName}
      </p>
    </div>
  );
}

export function AppShell({ orgId, orgName, role, userName }: Props) {
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const initial = (userName.trim()[0] ?? "?").toUpperCase();

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[16rem_minmax(0,1fr)]">
      <a
        href="#content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:rounded-lg focus:bg-popover focus:px-3 focus:py-2 focus:text-sm"
      >
        Skip to content
      </a>

      <aside className="glass sticky top-0 hidden h-screen flex-col border-y-0 border-l-0 bg-sidebar lg:flex">
        <SidebarHeader orgId={orgId} orgName={orgName} />
        <SideNav orgId={orgId} role={role} />
      </aside>

      <div className="flex min-w-0 flex-col">
        <header className="glass sticky top-0 z-30 flex h-14 items-center gap-2 border-x-0 border-t-0 px-4 lg:px-8">
          <Sheet open={open} onOpenChange={setOpen}>
            <SheetTrigger asChild>
              <Button variant="ghost" size="icon-sm" className="lg:hidden" aria-label="Open navigation">
                <MenuIcon />
              </Button>
            </SheetTrigger>
            <SheetContent side="left" className="w-72 gap-0 p-0">
              <SheetTitle className="sr-only">Navigation</SheetTitle>
              <SheetDescription className="sr-only">Pages in {orgName}</SheetDescription>
              <SidebarHeader
                orgId={orgId}
                orgName={orgName}
                onNavigate={() => {
                  setOpen(false);
                }}
              />
              <SideNav orgId={orgId} role={role} onNavigate={() => {
                  setOpen(false);
                }} />
            </SheetContent>
          </Sheet>
          <span className="truncate text-sm font-medium lg:hidden">{orgName}</span>

          <div className="ml-auto flex items-center gap-1 sm:gap-2">
            <Button variant="ghost" size="sm" asChild className="text-muted-foreground">
              <Link to="/orgs">
                <ArrowLeftRightIcon />
                <span className="hidden sm:inline">Switch organization</span>
              </Link>
            </Button>
            <ThemeToggle />
            <div className="ml-1 flex items-center gap-2 border-l pl-3">
              <span
                aria-hidden="true"
                className="grid size-7 place-items-center rounded-full bg-primary text-xs font-semibold text-primary-foreground"
              >
                {initial}
              </span>
              <span className="hidden text-sm leading-tight sm:block">
                {userName}
                <span className="block text-xs text-muted-foreground">{ROLE_LABELS[role]}</span>
              </span>
            </div>
            <Button
              variant="ghost"
              size="icon-sm"
              aria-label="Log out"
              onClick={() => {
                void logout().then(() => navigate({ to: "/login" }));
              }}
            >
              <LogOutIcon />
            </Button>
          </div>
        </header>
        <main id="content" className="mx-auto w-full max-w-6xl flex-1 px-4 py-8 lg:px-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
