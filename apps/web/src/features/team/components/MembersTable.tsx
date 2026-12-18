import { useSuspenseQuery } from "@tanstack/react-query";
import { Button } from "@workspace/ui/components/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@workspace/ui/components/select";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@workspace/ui/components/table";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState } from "@/components/EmptyState";
import { StatusBadge } from "@/components/StatusBadge";
import { ROLE_LABELS, type Role } from "@/lib/permissions";

import { useUpdateMember } from "../mutations";
import { membersQuery, type TeamFilters } from "../queries";
import { ROLES } from "../schemas";

interface Props {
  orgId: string;
  filters: TeamFilters;
  myUserId: string;
  myRole: Role;
  onPageChange: (page: number) => void;
}

export function MembersTable({ orgId, filters, myUserId, myRole, onPageChange }: Props) {
  const { data } = useSuspenseQuery(membersQuery(orgId, filters));
  const update = useUpdateMember(orgId);
  const lastPage = Math.max(1, Math.ceil(data.total / data.limit));

  if (data.items.length === 0) return <EmptyState title="No members yet" />;

  return (
    <div className="space-y-3">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Name</TableHead>
            <TableHead>Email</TableHead>
            <TableHead>Role</TableHead>
            <TableHead>Status</TableHead>
            <TableHead className="text-right">Actions</TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {data.items.map((m) => {
            const locked = m.role === "owner" && myRole !== "owner";
            return (
              <TableRow key={m.id}>
                <TableCell className="font-medium">
                  {m.full_name}
                  {m.user_id === myUserId ? <span className="ml-2 text-xs text-muted-foreground">(you)</span> : null}
                </TableCell>
                <TableCell>{m.email}</TableCell>
                <TableCell>
                  <Select
                    value={m.role}
                    disabled={locked || update.isPending}
                    onValueChange={(role) => {
                      update.mutate({ memberId: m.id, role: role as Role });
                    }}
                  >
                    <SelectTrigger size="sm" className="w-44" aria-label={`Role for ${m.full_name}`}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {ROLES.filter((r) => r !== "owner" || myRole === "owner").map((r) => (
                        <SelectItem key={r} value={r}>
                          {ROLE_LABELS[r]}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                </TableCell>
                <TableCell>
                  <StatusBadge status={m.status} />
                </TableCell>
                <TableCell className="text-right">
                  {locked ? null : m.status === "active" ? (
                    <ConfirmDialog
                      trigger={<Button variant="ghost" size="sm">Suspend</Button>}
                      title={`Suspend ${m.full_name}?`}
                      description="They lose access to this organization immediately. Their records stay. You can reactivate them later."
                      confirmLabel="Suspend"
                      onConfirm={() => {
                        update.mutate({ memberId: m.id, status: "suspended" });
                      }}
                    />
                  ) : (
                    <Button
                      variant="ghost"
                      size="sm"
                      onClick={() => {
                        update.mutate({ memberId: m.id, status: "active" });
                      }}
                    >
                      Reactivate
                    </Button>
                  )}
                </TableCell>
              </TableRow>
            );
          })}
        </TableBody>
      </Table>
      <div className="flex items-center justify-between text-sm text-muted-foreground">
        <span>
          Page {data.page} of {lastPage} ({data.total} members)
        </span>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" disabled={data.page <= 1} onClick={() => { onPageChange(data.page - 1); }}>
            Previous
          </Button>
          <Button variant="outline" size="sm" disabled={data.page >= lastPage} onClick={() => { onPageChange(data.page + 1); }}>
            Next
          </Button>
        </div>
      </div>
    </div>
  );
}
