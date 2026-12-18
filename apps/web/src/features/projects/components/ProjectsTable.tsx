import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";

import { columnHelper, DataTable, type Column } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";
import { SearchBox } from "@/components/SearchBox";
import { StatusBadge } from "@/components/StatusBadge";
import { can, type Role } from "@/lib/permissions";

import { projectsQuery } from "../queries";
import { LABELS, STATUSES, type ProjectSearch } from "../schemas";

type Project = components["schemas"]["ProjectOut"];

export function ProjectsTable({
  orgId,
  role,
  search,
  onSearchChange,
}: {
  orgId: string;
  role: Role;
  search: ProjectSearch;
  onSearchChange: (patch: Partial<ProjectSearch>) => void;
}) {
  const { data, isFetching } = useSuspenseQuery(projectsQuery(orgId, search));
  const showCosts = can(role, "cost:read");
  const filtered = search.q !== undefined || search.status !== undefined || search.client_id !== undefined || search.billing_type !== undefined;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SearchBox label="Search projects" value={search.q} onSearch={(q) => { onSearchChange({ q, page: 1 }); }} />
        {STATUSES.map((s) => (
          <Button
            key={s}
            variant={search.status === s ? "secondary" : "outline"}
            size="sm"
            aria-pressed={search.status === s}
            onClick={() => { onSearchChange({ status: search.status === s ? undefined : s, page: 1 }); }}
          >
            {LABELS[s]}
          </Button>
        ))}
      </div>
      <DataTable
        columns={projectColumns(orgId, showCosts)}
        data={data.items}
        total={data.total}
        page={data.page}
        limit={data.limit}
        sort={search.sort}
        isFetching={isFetching}
        onPageChange={(page) => { onSearchChange({ page }); }}
        onSortChange={(sort) => { onSearchChange({ sort, page: 1 }); }}
        empty={
          <EmptyState
            title={filtered ? "No projects match" : "No projects yet"}
            description={filtered ? "Try a different search or clear the filters." : "Projects belong to a client and are billed as a fixed fee or a retainer."}
            action={
              !filtered && can(role, "project:write") ? (
                <Button asChild>
                  <Link to="/orgs/$orgId/projects/new" params={{ orgId }}>Add project</Link>
                </Button>
              ) : undefined
            }
          />
        }
      />
    </div>
  );
}

function projectColumns(orgId: string, showCosts: boolean): Column<Project>[] {
  const h = columnHelper<Project>();
  const cols = [
    h.accessor("code", { id: "code", header: "Code" }),
    h.accessor("name", {
      id: "name",
      header: "Project",
      cell: (c) => (
        <Link
          to="/orgs/$orgId/projects/$projectId"
          params={{ orgId, projectId: c.row.original.id }}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {c.getValue()}
        </Link>
      ),
    }),
    h.accessor("client_name", { id: "client_name", header: "Client", enableSorting: false }),
    h.accessor("billing_type", { id: "billing_type", header: "Billing", enableSorting: false, cell: (c) => LABELS[c.getValue()] }),
    h.accessor("budget_paise", { id: "budget_paise", header: "Budget", enableSorting: false, cell: (c) => <Money paise={c.getValue()} /> }),
    ...(showCosts
      ? [
          h.accessor((p) => p.cost_total_paise ?? 0, {
            id: "cost_total_paise",
            header: "Costs",
            enableSorting: false,
            cell: (c) => <Money paise={c.getValue()} />,
          }),
        ]
      : []),
    h.accessor("status", { id: "status", header: "Status", enableSorting: false, cell: (c) => <StatusBadge status={c.getValue()} /> }),
  ];
  return h.columns(cols as never) as Column<Project>[];
}
