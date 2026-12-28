import type { CSSProperties, ReactNode } from "react";

import { cn } from "@workspace/ui/lib/utils";
import { prefersReducedMotion, useReveal } from "@/lib/use-reveal";
import { useEffect, useState } from "react";

/** Fades and lifts its content in when scrolled into view. Children can use .grow-x, .grow-y and .pop. */
export function Reveal({
  children,
  delay = 0,
  className,
  as: Tag = "div",
}: {
  children: ReactNode;
  delay?: number;
  className?: string;
  as?: "div" | "li" | "section";
}) {
  const [ref, seen] = useReveal<HTMLDivElement>();
  const style = { "--d": `${String(delay)}ms` } as CSSProperties;
  return (
    <Tag ref={ref as never} data-in={seen} style={style} className={cn("reveal", className)}>
      {children}
    </Tag>
  );
}

/** Counts from 0 to `to` when first seen. Shows the final value straight away under reduced motion. */
export function CountUp({
  to,
  format,
  duration = 1400,
}: {
  to: number;
  format: (n: number) => string;
  duration?: number;
}) {
  const [ref, seen] = useReveal<HTMLSpanElement>(0.5);
  const [value, setValue] = useState(() => (prefersReducedMotion() ? to : 0));

  useEffect(() => {
    if (!seen || prefersReducedMotion()) return;
    let raf = 0;
    const start = performance.now();
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / duration);
      setValue(to * (1 - Math.pow(1 - t, 3)));
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => {
      cancelAnimationFrame(raf);
    };
  }, [seen, to, duration]);

  return (
    <span ref={ref} className="tabular">
      {format(value)}
    </span>
  );
}
