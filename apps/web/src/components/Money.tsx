import { formatPaise } from "@/lib/money";

export function Money({ paise, className }: { paise: number; className?: string }) {
  return <span className={`tabular-nums ${className ?? ""}`}>{formatPaise(paise)}</span>;
}
