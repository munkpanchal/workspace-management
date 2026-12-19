import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs";
import type { ReactNode } from "react";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { ClientBalances } from "@/features/payments/components/ClientBalances";
import { projectsQuery } from "@/features/projects/queries";
import { LABELS } from "@/features/projects/schemas";
import { formatBps } from "@/lib/money";
import { can, type Role } from "@/lib/permissions";

import { useArchiveClient, useDeleteClient } from "../mutations";
import { ContactsPanel } from "./ContactsPanel";

type Client = components["schemas"]["ClientOut"];
export type ClientTab = "overview" | "contacts" | "projects";

const TABS: readonly string[] = ["overview", "contacts", "projects"];
const isTab = (v: string): v is ClientTab => TABS.includes(v);

export function ClientHub({
  orgId,
  client,
  role,
  tab,
  onTabChange,
  onDeleted,
}: {
  orgId: string;
  client: Client;
  role: Role;
  tab: ClientTab;
  onTabChange: (tab: ClientTab) => void;
  onDeleted: () => void;
}) {
  const archive = useArchiveClient(orgId, client.id);
  const remove = useDeleteClient(orgId, client.id);
  const canWrite = can(role, "client:write");
  const archived = client.status === "archived";
  const tds =
    client.default_tds_section || client.default_tds_rate_bps != null
      ? [client.default_tds_section, client.default_tds_rate_bps == null ? null : formatBps(client.default_tds_rate_bps)]
          .filter(Boolean)
          .join(" at ")
      : null;

  return (
    <>
      <PageHeader
        title={client.name}
        description={client.legal_name ?? undefined}
        actions={
          canWrite ? (
            <>
              <Button variant="outline" asChild>
                <Link to="/orgs/$orgId/clients/$clientId/edit" params={{ orgId, clientId: client.id }}>Edit</Link>
              </Button>
              <Button variant="outline" disabled={archive.isPending} onClick={() => { archive.mutate(!archived); }}>
                {archived ? "Unarchive" : "Archive"}
              </Button>
              <ConfirmDialog
                trigger={<Button variant="destructive">Delete</Button>}
                title={`Delete ${client.name}?`}
                description="This permanently removes the client and its contacts. Clients with projects cannot be deleted; archive them instead."
                confirmLabel="Delete client"
                onConfirm={() => {
                  remove.mutate(undefined, { onSuccess: onDeleted });
                }}
              />
            </>
          ) : undefined
        }
      />
      <Tabs value={tab} onValueChange={(v) => { if (isTab(v)) onTabChange(v); }}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          <TabsTrigger value="contacts">Contacts</TabsTrigger>
          <TabsTrigger value="projects">Projects</TabsTrigger>
        </TabsList>
        <TabsContent value="overview" className="pt-4">
          {can(role, "payment:read") ? <ClientBalances orgId={orgId} clientId={client.id} /> : null}
          <dl className="grid max-w-2xl gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
            <Item label="Status"><StatusBadge status={client.status} /></Item>
            <Item label="Billing email">{client.email}</Item>
            <Item label="GSTIN">{client.gstin}</Item>
            <Item label="PAN">{client.pan}</Item>
            <Item label="State code">{client.state_code}</Item>
            <Item label="Payment terms">
              {client.payment_terms_days == null ? null : `${String(client.payment_terms_days)} days`}
            </Item>
            <Item label="Default TDS">{tds}</Item>
            <Item label="Billing address" wide>{client.billing_address}</Item>
          </dl>
        </TabsContent>
        <TabsContent value="contacts" className="pt-4">
          <ContactsPanel orgId={orgId} clientId={client.id} canWrite={canWrite} />
        </TabsContent>
        <TabsContent value="projects" className="pt-4">
          <ClientProjects orgId={orgId} clientId={client.id} role={role} archived={archived} />
        </TabsContent>
      </Tabs>
    </>
  );
}

function Item({ label, children, wide }: { label: string; children: ReactNode; wide?: boolean }) {
  return (
    <div className={wide ? "sm:col-span-2" : undefined}>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5 whitespace-pre-line">{children || "Not set"}</dd>
    </div>
  );
}

function ClientProjects({ orgId, clientId, role, archived }: { orgId: string; clientId: string; role: Role; archived: boolean }) {
  const { data } = useSuspenseQuery(projectsQuery(orgId, { page: 1, limit: 100, sort: "code", client_id: clientId }));
  const canAdd = can(role, "project:write") && !archived;
  const showCosts = can(role, "cost:read");
  return (
    <div className="space-y-4">
      {canAdd ? (
        <div className="flex justify-end">
          <Button asChild>
            <Link to="/orgs/$orgId/projects/new" params={{ orgId }} search={{ client: clientId }}>Add project</Link>
          </Button>
        </div>
      ) : null}
      {data.items.length === 0 ? (
        <EmptyState title="No projects yet" description="Projects for this client appear here." />
      ) : (
        <ul className="divide-y rounded-md border">
          {data.items.map((p) => (
            <li key={p.id} className="flex items-center justify-between gap-4 px-4 py-3 text-sm">
              <div>
                <Link
                  to="/orgs/$orgId/projects/$projectId"
                  params={{ orgId, projectId: p.id }}
                  className="font-medium text-primary underline-offset-4 hover:underline"
                >
                  {p.code} {p.name}
                </Link>
                <span className="ml-2 text-muted-foreground">{LABELS[p.billing_type]}</span>
              </div>
              <div className="flex items-center gap-4">
                <span className="text-muted-foreground">Budget <Money paise={p.budget_paise} /></span>
                {showCosts ? <span className="text-muted-foreground">Costs <Money paise={p.cost_total_paise ?? 0} /></span> : null}
                <StatusBadge status={p.status} />
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
