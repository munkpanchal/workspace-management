import { Button } from "@workspace/ui/components/button";

import { ErrorState } from "@/components/ErrorState";

import { useDownloadExport, type ExportKind } from "./mutations";

const FILES: readonly { kind: ExportKind; label: string }[] = [
  { kind: "invoices", label: "Invoices" },
  { kind: "payments", label: "Payments" },
  { kind: "clients", label: "Clients" },
];

export function ExportButtons({ orgId }: { orgId: string }) {
  const download = useDownloadExport(orgId);
  return (
    <div className="space-y-3">
      <p className="text-sm text-muted-foreground">
        CSV files for a spreadsheet. Amounts are in rupees. Everything in the organization is included.
      </p>
      <div className="flex flex-wrap gap-2">
        {FILES.map(({ kind, label }) => (
          <Button
            key={kind}
            variant="outline"
            disabled={download.isPending}
            onClick={() => { download.mutate(kind); }}
          >
            {download.isPending && download.variables === kind ? "Preparing..." : `Export ${label.toLowerCase()}`}
          </Button>
        ))}
      </div>
      {download.isError ? <ErrorState error={download.error} /> : null}
    </div>
  );
}
