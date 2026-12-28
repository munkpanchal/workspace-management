import * as React from "react"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { Slot } from "radix-ui"
import { ArrowUpRightIcon } from "lucide-react"

/*
 * Pill buttons. The primary action is a solid ink pill. Navigation calls to action opt in to a round
 * brand-colour chip holding an arrow (`arrow`); submits and in-app actions stay plain. No gradients, no glow.
 */
const buttonVariants = cva(
  "group/button inline-flex shrink-0 items-center justify-center gap-2 rounded-full text-sm font-medium whitespace-nowrap transition-[background-color,color,border-color,box-shadow,transform] outline-none focus-visible:ring-[3px] focus-visible:ring-ring/40 active:scale-[0.985] disabled:pointer-events-none disabled:opacity-50 aria-invalid:border-destructive aria-invalid:ring-destructive/20 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default: "bg-foreground text-background hover:bg-foreground/90",
        destructive: "bg-destructive text-white hover:bg-destructive/90 focus-visible:ring-destructive/30",
        outline: "border border-input bg-card text-foreground shadow-xs hover:bg-accent",
        secondary: "bg-secondary text-secondary-foreground hover:bg-secondary/70",
        ghost: "text-foreground hover:bg-accent",
        link: "rounded-none text-primary underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 px-5 has-[>svg]:px-4",
        xs: "h-6 gap-1 px-2.5 text-xs [&_svg:not([class*='size-'])]:size-3",
        sm: "h-8 gap-1.5 px-4 has-[>svg]:px-3",
        lg: "h-12 px-6 text-base has-[>svg]:px-5",
        icon: "size-10",
        "icon-xs": "size-6 [&_svg:not([class*='size-'])]:size-3",
        "icon-sm": "size-8",
        "icon-lg": "size-12",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  }
)

// Chip size and the trailing padding that tucks it into the pill's curve.
const chipBySize = {
  default: { pad: "pr-1.5", chip: "size-7", icon: "size-3.5" },
  sm: { pad: "pr-1", chip: "size-6", icon: "size-3" },
  lg: { pad: "pr-2", chip: "size-8", icon: "size-4" },
} as const

function Chip({ size }: { size: keyof typeof chipBySize }) {
  const c = chipBySize[size]
  return (
    <span
      data-slot="button-chip"
      aria-hidden="true"
      className={cn(
        "grid place-items-center rounded-full bg-primary text-primary-foreground transition-transform group-hover/button:translate-x-0.5 group-hover/button:-translate-y-px",
        c.chip
      )}
    >
      <ArrowUpRightIcon className={c.icon} />
    </span>
  )
}

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  arrow = false,
  children,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean
    /** Trailing arrow chip, for navigation calls to action only (text sizes). Off for submits and in-app actions. */
    arrow?: boolean
  }) {
  const chipSize: keyof typeof chipBySize | null =
    arrow && (size === "default" || size === "sm" || size === "lg")
      ? size
      : null
  const classes = cn(buttonVariants({ variant, size }), chipSize && chipBySize[chipSize].pad, className)

  if (asChild) {
    // Slot needs exactly one child, so the chip goes inside that child (usually a Link).
    const only = React.Children.only(children)
    const content =
      chipSize && React.isValidElement<{ children?: React.ReactNode }>(only)
        ? React.cloneElement(only, undefined, only.props.children, <Chip key="chip" size={chipSize} />)
        : only
    return (
      <Slot.Root data-slot="button" data-variant={variant} data-size={size} className={classes} {...props}>
        {content}
      </Slot.Root>
    )
  }

  return (
    <button data-slot="button" data-variant={variant} data-size={size} className={classes} {...props}>
      {children}
      {chipSize ? <Chip size={chipSize} /> : null}
    </button>
  )
}

export { Button, buttonVariants }
