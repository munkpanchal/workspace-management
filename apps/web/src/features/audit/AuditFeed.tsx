import { useSuspenseInfiniteQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Button } from "@workspace/ui/components/button";

import { EmptyState } from "@/components/EmptyState";

import { auditFeedQuery, ENTITY_TYPES, type EntityType } from "./queries";

const WHEN = new Intl.DateTimeFormat("en-IN", { dateStyle: "medium", timeStyle: "short", timeZone: "Asia/Kolkata" });

function show(v: unknown): string {
  if (v === null || v === undefined) return "empty";
  if (typeof v === "string" || typeof v === "number" || typeof v === "boolean") return String(v);
  return JSON.stringify(v);
}

/** Changes are {field: {old?, new?}}. Anything else is shown as-is rather than dropped. */
function describe(changes: Record<string, unknown>): string[] {
  return Object.entries(changes).map(([field, change]) => {
    if (change && typeof change === "object" && ("old" in change || "new" in change)) {
      const c = change as { old?: unknown; new?: unknown };
      if ("old" in c && "new" in c) return `${field}: ${show(c.old)} to ${show(c.new)}`;
      return "new" in c ? `${field}: ${show(c.new)}` : `${field}: was ${show(c.old)}`;
    }
    return `${field}: ${show(change)}`;
  });
}

function EntityLink({ orgId, type, id }: { orgId: string; type: string; id: string }) {
  const label = type.replace("_", " ");
  if (type === "invoice") return <Link to="/orgs/$orgId/invoices/$invoiceId" params={{ orgId, invoiceId: id }} className="text-primary underline-offset-4 hover:underline">{label}</Link>;
  if (type === "payment") return <Link to="/orgs/$orgId/payments/$paymentId" params={{ orgId, paymentId: id }} className="text-primary underline-offset-4 hover:underline">{label}</Link>;
  if (type === "retainer") return <Link to="/orgs/$orgId/retainers/$retainerId" params={{ orgId, retainerId: id }} className="text-primary underline-offset-4 hover:underline">{label}</Link>;
  return <span>{label}</span>;
}

export function AuditFeed({ orgId, entityType, onEntityTypeChange }: { orgId: string; entityType: EntityType | undefined; onEntityTypeChange: (t: EntityType | undefined) => void }) {
  const { data, fetchNextPage, hasNextPage, isFetchingNextPage } = useSuspenseInfiniteQuery(auditFeedQuery(orgId, entityType));
  const items = data.pages.flatMap((p) => p.items);
  return (
    <div className="space-y-4">
      <div className="flex items-center gap-2">
        <label htmlFor="audit-type" className="text-sm text-muted-foreground">Record type</label>
        <select
          id="audit-type"
          className="h-9 rounded-md border bg-background px-2 text-sm"
          value={entityType ?? ""}
          onChange={(e) => { onEntityTypeChange(ENTITY_TYPES.find((t) => t === e.target.value)); }}
        >
          <option value="">All</option>
          {ENTITY_TYPES.map((t) => <option key={t} value={t}>{t.replace("_", " ")}</option>)}
        </select>
      </div>
      {items.length === 0 ? (
        <EmptyState title="Nothing recorded" description="Changes to money-related records appear here." />
      ) : (
        <ol className="divide-y rounded-lg border" aria-label="Audit log">
          {items.map((i) => (
            <li key={i.id} className="space-y-1 p-3 text-sm">
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                <span className="font-medium">{i.action}</span>
                <EntityLink orgId={orgId} type={i.entity_type} id={i.entity_id} />
                <span className="text-muted-foreground">by {i.actor?.full_name ?? i.actor?.email ?? "the system"}</span>
                <time className="ml-auto text-muted-foreground" dateTime={i.created_at}>{WHEN.format(new Date(i.created_at))}</time>
              </div>
              {Object.keys(i.changes).length > 0 ? (
                <ul className="text-muted-foreground">
                  {describe(i.changes).map((line) => <li key={line} className="break-words">{line}</li>)}
                </ul>
              ) : null}
            </li>
          ))}
        </ol>
      )}
      {hasNextPage ? (
        <Button variant="outline" disabled={isFetchingNextPage} onClick={() => { void fetchNextPage(); }}>
          {isFetchingNextPage ? "Loading..." : "Load older entries"}
        </Button>
      ) : null}
    </div>
  );
}
