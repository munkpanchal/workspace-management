import { useQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import { toast } from "sonner";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { columnHelper, DataTable, EmptyState } from "@/components/DataTable";
import { ErrorState } from "@/components/ErrorState";
import { SearchBox } from "@/components/SearchBox";
import { StatusBadge } from "@/components/StatusBadge";

import { platformOrgsQuery, useSetSuspended, type PlatformSearch } from "../queries";

interface Org {
  id: string;
  name: string;
  created_at: string;
  member_count: number;
  owner_emails: string[];
  suspended_at: string | null;
}

const column = columnHelper<Org>();

interface Props {
  search: PlatformSearch;
  onSearchChange: (patch: Partial<PlatformSearch>) => void;
}

export function OrganizationsTable({ search, onSearchChange }: Props) {
  const { data, error, isFetching, refetch } = useQuery(platformOrgsQuery(search));
  const setSuspended = useSetSuspended();

  const change = (org: Org, suspend: boolean) => {
    setSuspended.mutate(
      { orgId: org.id, suspend },
      {
        onSuccess: () => toast.success(`${org.name} ${suspend ? "suspended" : "reactivated"}`),
        onError: (e) => toast.error(e.message),
      },
    );
  };

  const columns = column.columns([
    column.accessor("name", { header: "Organization", enableSorting: false }),
    column.accessor((o) => o.owner_emails.join(", "), { id: "owners", header: "Owners", enableSorting: false }),
    column.accessor("member_count", { header: "Members", enableSorting: false }),
    column.accessor((o) => new Date(o.created_at).toLocaleDateString("en-IN"), {
      id: "created",
      header: "Created",
      enableSorting: false,
    }),
    column.display({
      id: "status",
      header: "Status",
      cell: ({ row }) => <StatusBadge status={row.original.suspended_at ? "suspended" : "active"} />,
    }),
    column.display({
      id: "actions",
      header: "",
      cell: ({ row }) => {
        const org = row.original;
        const suspend = !org.suspended_at;
        const label = suspend ? "Suspend" : "Reactivate";
        return (
          <ConfirmDialog
            trigger={
              <Button variant="outline" size="sm" disabled={setSuspended.isPending}>
                {label}
              </Button>
            }
            title={`${label} ${org.name}?`}
            description={
              suspend
                ? "Every member loses access to this organization until you reactivate it. No data is deleted."
                : "Members get their access back."
            }
            confirmLabel={label}
            onConfirm={() => {
              change(org, suspend);
            }}
          />
        );
      },
    }),
  ]);

  if (error) return <ErrorState error={error} onRetry={() => void refetch()} />;

  return (
    <div className="space-y-4">
      <SearchBox
        label="Search organizations"
        value={search.q}
        onSearch={(q) => {
          onSearchChange({ q, page: 1 });
        }}
      />
      <DataTable
        columns={columns}
        data={data?.items ?? []}
        total={data?.total ?? 0}
        page={search.page}
        limit={search.limit}
        sort={undefined}
        onSortChange={() => undefined}
        onPageChange={(page) => {
          onSearchChange({ page });
        }}
        isFetching={isFetching}
        empty={<EmptyState title="No organizations" description="Nothing matches this search." />}
      />
    </div>
  );
}
