import { useSuspenseQuery } from "@tanstack/react-query";
import { Link } from "@tanstack/react-router";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@workspace/ui/components/table";

import { EmptyState } from "@/components/EmptyState";
import { Money } from "@/components/Money";

import { marginQuery } from "../queries";

export const formatPct = (pct: number | null) => (pct === null ? "n/a" : `${pct.toFixed(2)}%`);

export function MarginTable({ orgId }: { orgId: string }) {
  const { data } = useSuspenseQuery(marginQuery(orgId));
  if (data.projects.length === 0) return <EmptyState title="No projects yet" />;
  return (
    <Table>
      <TableHeader>
        <TableRow>
          <TableHead>Project</TableHead>
          <TableHead>Client</TableHead>
          <TableHead className="text-right">Revenue</TableHead>
          <TableHead className="text-right">Cost</TableHead>
          <TableHead className="text-right">Margin</TableHead>
          <TableHead className="text-right">Margin %</TableHead>
        </TableRow>
      </TableHeader>
      <TableBody>
        {data.projects.map((p) => (
          <TableRow key={p.project_id}>
            <TableCell>
              <Link to="/orgs/$orgId/projects/$projectId" params={{ orgId, projectId: p.project_id }} className="text-primary underline-offset-4 hover:underline">
                {p.code} {p.name}
              </Link>
            </TableCell>
            <TableCell>{p.client_name}</TableCell>
            <TableCell className="text-right"><Money paise={p.revenue_taxable_paise} /></TableCell>
            <TableCell className="text-right"><Money paise={p.cost_paise} /></TableCell>
            <TableCell className={`text-right ${p.margin_paise < 0 ? "text-destructive" : ""}`}><Money paise={p.margin_paise} /></TableCell>
            <TableCell className="text-right tabular-nums">{formatPct(p.margin_pct)}</TableCell>
          </TableRow>
        ))}
        <TableRow>
          <TableCell className="font-semibold">All projects</TableCell>
          <TableCell />
          <TableCell className="text-right font-semibold"><Money paise={data.totals.revenue_taxable_paise} /></TableCell>
          <TableCell className="text-right font-semibold"><Money paise={data.totals.cost_paise} /></TableCell>
          <TableCell className="text-right font-semibold"><Money paise={data.totals.margin_paise} /></TableCell>
          <TableCell className="text-right font-semibold tabular-nums">{formatPct(data.totals.margin_pct)}</TableCell>
        </TableRow>
      </TableBody>
    </Table>
  );
}
