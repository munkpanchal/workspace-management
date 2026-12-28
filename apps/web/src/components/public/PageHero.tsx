import { Fragment, type CSSProperties, type ReactNode } from "react";

const d = (ms: number) => ({ "--d": `${String(ms)}ms` }) as CSSProperties;

/** Shared top of the inner public pages: eyebrow, staggered headline, intro, optional extras and visual. */
export function PageHero({
  eyebrow,
  title,
  accent,
  intro,
  children,
  visual,
}: {
  eyebrow: string;
  title: string;
  accent: string;
  intro: string;
  children?: ReactNode;
  visual?: ReactNode;
}) {
  const words = title.split(" ");
  return (
    <section className="relative isolate overflow-hidden">
      <div aria-hidden="true" className="ring-spin pointer-events-none absolute top-1/2 -right-40 -z-10 size-[44rem] -translate-y-1/2 rounded-full border border-dashed border-primary/15" />
      <div className="mx-auto grid max-w-6xl items-center gap-14 px-4 py-20 lg:py-28 lg:grid-cols-[1.1fr_0.9fr]">
        <div>
          <span className="word-in inline-flex rounded-full border bg-card px-3.5 py-1.5 text-xs font-medium tracking-wide text-muted-foreground uppercase">{eyebrow}</span>
          <h1 className="mt-6 text-5xl leading-[1.05] font-semibold tracking-tight sm:text-6xl">
            {words.map((w, i) => (
              <Fragment key={`${w}-${String(i)}`}>
                <span className="word-in" style={d(120 + i * 80)}>
                  {w}
                </span>{" "}
              </Fragment>
            ))}
            <span className="word-in text-primary" style={d(120 + words.length * 80)}>
              {accent}
            </span>
          </h1>
          <p className="word-in mt-6 max-w-xl text-lg leading-relaxed text-muted-foreground" style={d(200 + words.length * 80)}>
            {intro}
          </p>
          {children ? (
            <div className="word-in mt-8" style={d(320 + words.length * 80)}>
              {children}
            </div>
          ) : null}
        </div>
        {visual}
      </div>
    </section>
  );
}
