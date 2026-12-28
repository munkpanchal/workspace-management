import { Badge } from "@workspace/ui/components/badge";

type Variant = "default" | "secondary" | "destructive" | "outline" | "success" | "warning";

const VARIANTS: Record<string, Variant> = {
  active: "success",
  paid: "success",
  issued: "default",
  sent: "default",
  partially_paid: "warning",
  pending: "warning",
  suspended: "destructive",
  void: "destructive",
  overdue: "destructive",
  failed: "destructive",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge variant={VARIANTS[status] ?? "outline"}>{status.replaceAll("_", " ")}</Badge>;
}
