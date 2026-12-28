import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, Link, redirect } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { Card, CardDescription, CardHeader, CardTitle } from "@workspace/ui/components/card";

import { EmptyState } from "@/components/EmptyState";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { meQuery } from "@/features/auth/queries";
import { ROLE_LABELS, type Role } from "@/lib/permissions";

export const Route = createFileRoute("/orgs/")({
  loader: async ({ context }) => {
    const me = await context.queryClient.query(meQuery);
    // A superadmin who belongs to no organization has nothing to pick here.
    if (me.is_superadmin && me.memberships.length === 0) throw redirect({ to: "/platform" });
  },
  component: function OrgPicker() {
    const { data } = useSuspenseQuery(meQuery);
    return (
      <div className="mx-auto max-w-2xl p-8">
        <PageHeader
          title="Your organizations"
          description={`Signed in as ${data.user.email}`}
          actions={
            data.is_superadmin ? (
              <Button variant="outline" asChild>
                <Link to="/platform">All organizations</Link>
              </Button>
            ) : undefined
          }
        />
        {data.memberships.length === 0 ? (
          <EmptyState title="No organizations" description="Ask an owner to invite you, or create one." />
        ) : (
          <ul className="space-y-3">
            {data.memberships.map((m) => (
              <li key={m.org_id}>
                {m.status === "active" && !m.org_suspended ? (
                  <Link to="/orgs/$orgId" params={{ orgId: m.org_id }} className="block">
                    <OrgCard name={m.org_name} role={m.role} status="active" />
                  </Link>
                ) : (
                  <div aria-disabled="true" className="opacity-60">
                    <OrgCard name={m.org_name} role={m.role} status={m.org_suspended ? "suspended" : m.status} />
                  </div>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>
    );
  },
});

function OrgCard({ name, role, status }: { name: string; role: Role; status: string }) {
  return (
    <Card className="transition-colors hover:bg-accent">
      <CardHeader>
        <CardTitle className="flex items-center justify-between">
          {name}
          {status === "active" ? null : <StatusBadge status={status} />}
        </CardTitle>
        <CardDescription>{ROLE_LABELS[role]}</CardDescription>
      </CardHeader>
    </Card>
  );
}
