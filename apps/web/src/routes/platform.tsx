import { createFileRoute, Link, notFound, redirect } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import { z } from "zod";

import { PageHeader } from "@/components/PageHeader";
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
    return (
      <div className="mx-auto max-w-6xl p-8">
        <PageHeader
          title="All organizations"
          description="Platform administration. Organization data stays private to its members."
          actions={
            <Button variant="outline" asChild>
              <Link to="/orgs">Your organizations</Link>
            </Button>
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
