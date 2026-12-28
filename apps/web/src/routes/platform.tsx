import { useSuspenseQuery } from "@tanstack/react-query";
import { createFileRoute, Link, notFound, redirect } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
import { logout } from "@/features/auth/mutations";
import { meQuery } from "@/features/auth/queries";
import { OrganizationsTable } from "@/features/platform/components/OrganizationsTable";
import { listSearchShape } from "@/lib/list-search";
import { bootstrapAuth } from "@/lib/session";

const { page, limit, q } = listSearchShape;

export const Route = createFileRoute("/platform")({
  validateSearch: z.object({ page, limit, q }),
  // UX only: the API answers 404 to anyone who is not the superadmin.
  beforeLoad: async ({ context, location }) => {
    await bootstrapAuth();
    if (!context.auth.getToken()) {
      throw redirect({ to: "/login", search: { redirect: location.href } });
    }
    const me = await context.queryClient.query(meQuery);
    if (!me.is_superadmin) throw notFound();
  },
  component: function Platform() {
    const search = Route.useSearch();
    const navigate = Route.useNavigate();
    const { data: me } = useSuspenseQuery(meQuery);
    return (
      <div className="mx-auto max-w-6xl p-8">
        <PageHeader
          title="All organizations"
          description="Platform administration. Organization data stays private to its members."
          actions={
            <>
              {me.memberships.length > 0 ? (
                <Button variant="outline" asChild>
                  <Link to="/orgs">Your organizations</Link>
                </Button>
              ) : null}
              <Button
                variant="ghost"
                onClick={() => {
                  void logout().then(() => navigate({ to: "/login" }));
                }}
              >
                Log out
              </Button>
            </>
          }
        />
        <OrganizationsTable
          search={search}
          onSearchChange={(patch) => {
            void navigate({ search: (prev) => ({ ...prev, ...patch }) });
          }}
        />
      </div>
    );
  },
});
