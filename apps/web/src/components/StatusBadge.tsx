import { Badge } from "@workspace/ui/components/badge";

const VARIANTS: Record<string, "default" | "secondary" | "destructive" | "outline"> = {
  active: "secondary",
  suspended: "destructive",
};

export function StatusBadge({ status }: { status: string }) {
  return <Badge variant={VARIANTS[status] ?? "outline"}>{status.replaceAll("_", " ")}</Badge>;
}
