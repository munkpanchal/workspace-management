import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";
import type { components } from "@workspace/api-client";

import { columnHelper, DataTable, type Column } from "@/components/DataTable";
import { EmptyState } from "@/components/EmptyState";
import { SearchBox } from "@/components/SearchBox";
import { StatusBadge } from "@/components/StatusBadge";
import { can, type Role } from "@/lib/permissions";

import { clientsQuery } from "../queries";
import type { ClientSearch } from "../schemas";

type Client = components["schemas"]["ClientOut"];

export function ClientsTable({
  orgId,
  role,
  search,
  onSearchChange,
}: {
  orgId: string;
  role: Role;
  search: ClientSearch;
  onSearchChange: (patch: Partial<ClientSearch>) => void;
}) {
  const { data, isFetching } = useSuspenseQuery(clientsQuery(orgId, search));
  const columns = clientColumns(orgId);
  const filtered = search.q !== undefined || search.status !== undefined;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-2">
        <SearchBox label="Search clients" value={search.q} onSearch={(q) => { onSearchChange({ q, page: 1 }); }} />
        <Button
          variant={search.status === "archived" ? "secondary" : "outline"}
          onClick={() => { onSearchChange({ status: search.status === "archived" ? undefined : "archived", page: 1 }); }}
          aria-pressed={search.status === "archived"}
        >
          Archived
        </Button>
      </div>
      <DataTable
        columns={columns}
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
            title={filtered ? "No clients match" : "No clients yet"}
            description={filtered ? "Try a different search or clear the filters." : "Add your first client to start tracking projects and invoices."}
            action={
              !filtered && can(role, "client:write") ? (
                <Button asChild>
                  <Link to="/orgs/$orgId/clients/new" params={{ orgId }}>Add client</Link>
                </Button>
              ) : undefined
            }
          />
        }
      />
    </div>
  );
}

function clientColumns(orgId: string): Column<Client>[] {
  const h = columnHelper<Client>();
  return h.columns([
    h.accessor("name", {
      id: "name",
      header: "Name",
      cell: (c) => (
        <Link
          to="/orgs/$orgId/clients/$clientId"
          params={{ orgId, clientId: c.row.original.id }}
          className="font-medium text-primary underline-offset-4 hover:underline"
        >
          {c.getValue()}
        </Link>
      ),
    }),
    h.accessor("email", { id: "email", header: "Email", enableSorting: false, cell: (c) => c.getValue() ?? "" }),
    h.accessor("gstin", { id: "gstin", header: "GSTIN", enableSorting: false, cell: (c) => c.getValue() ?? "" }),
    h.accessor("status", { id: "status", header: "Status", cell: (c) => <StatusBadge status={c.getValue()} /> }),
    h.accessor("created_at", { id: "created_at", header: "Added", cell: (c) => c.getValue().slice(0, 10) }),
  ]);
}
