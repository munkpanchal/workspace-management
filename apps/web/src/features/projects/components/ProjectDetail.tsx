import { Link } from "@tanstack/react-router";
import type { components } from "@workspace/api-client";
import { Button } from "@workspace/ui/components/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@workspace/ui/components/tabs";
import type { ReactNode } from "react";

import { ConfirmDialog } from "@/components/ConfirmDialog";
import { Money } from "@/components/Money";
import { PageHeader } from "@/components/PageHeader";
import { StatusBadge } from "@/components/StatusBadge";
import { can, type Role } from "@/lib/permissions";

import { useDeleteProject } from "../mutations";
import { LABELS } from "../schemas";
import { CostsPanel } from "./CostsPanel";

type Project = components["schemas"]["ProjectOut"];
export type ProjectTab = "overview" | "costs";

export function ProjectDetail({
  orgId,
  project,
  role,
  tab,
  onTabChange,
  onDeleted,
}: {
  orgId: string;
  project: Project;
  role: Role;
  tab: ProjectTab;
  onTabChange: (tab: ProjectTab) => void;
  onDeleted: () => void;
}) {
  const remove = useDeleteProject(orgId, project.id);
  const canWrite = can(role, "project:write");
  const showCosts = can(role, "cost:read");
  // A hand-typed ?tab=costs also falls back for roles without cost:read.
  const active = tab === "costs" && !showCosts ? "overview" : tab;

  return (
    <>
      <PageHeader
        title={`${project.code} ${project.name}`}
        description={project.client_name}
        actions={
          canWrite ? (
            <>
              <Button variant="outline" asChild>
                <Link to="/orgs/$orgId/projects/$projectId/edit" params={{ orgId, projectId: project.id }}>Edit</Link>
              </Button>
              <ConfirmDialog
                trigger={<Button variant="destructive">Delete</Button>}
                title={`Delete ${project.code}?`}
                description="This permanently removes the project. Projects with costs or invoices cannot be deleted; mark them completed or cancelled instead."
                confirmLabel="Delete project"
                onConfirm={() => {
                  remove.mutate(undefined, { onSuccess: onDeleted });
                }}
              />
            </>
          ) : undefined
        }
      />
      <Tabs value={active} onValueChange={(v) => { if (v === "overview" || v === "costs") onTabChange(v); }}>
        <TabsList>
          <TabsTrigger value="overview">Overview</TabsTrigger>
          {showCosts ? <TabsTrigger value="costs">Costs</TabsTrigger> : null}
        </TabsList>
        <TabsContent value="overview" className="pt-4">
          <dl className="grid max-w-2xl gap-x-8 gap-y-3 text-sm sm:grid-cols-2">
            <Item label="Client">
              <Link
                to="/orgs/$orgId/clients/$clientId"
                params={{ orgId, clientId: project.client_id }}
                className="text-primary underline-offset-4 hover:underline"
              >
                {project.client_name}
              </Link>
            </Item>
            <Item label="Status"><StatusBadge status={project.status} /></Item>
            <Item label="Billing">{LABELS[project.billing_type]}</Item>
            <Item label="Budget"><Money paise={project.budget_paise} /></Item>
            <Item label="Start date">{project.start_date}</Item>
            <Item label="End date">{project.end_date}</Item>
            {showCosts ? <Item label="Total costs"><Money paise={project.cost_total_paise ?? 0} /></Item> : null}
          </dl>
        </TabsContent>
        {showCosts ? (
          <TabsContent value="costs" className="pt-4">
            <CostsPanel orgId={orgId} projectId={project.id} canWrite={can(role, "cost:write")} />
          </TabsContent>
        ) : null}
      </Tabs>
    </>
  );
}

function Item({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div>
      <dt className="text-muted-foreground">{label}</dt>
      <dd className="mt-0.5">{children || "Not set"}</dd>
    </div>
  );
}
