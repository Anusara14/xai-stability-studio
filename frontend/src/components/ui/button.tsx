/* Hallmark · component: button · genre: modern-minimal · theme: Cobalt
 * states: default · hover · focus · active · disabled · loading · error (aria-invalid) · success (data-state=done)
 * One solid cobalt primary at 6px radius; outline and quiet variants carry everything else.
 */
import { Button as ButtonPrimitive } from "@base-ui/react/button"
import { cva, type VariantProps } from "class-variance-authority"
import { cn } from "cn"
import { LoaderCircle } from "lucide-react"

const buttonVariants = cva(
  [
    "group/button relative inline-flex shrink-0 items-center justify-center gap-2 rounded-[var(--radius-control)]",
    "border font-medium whitespace-nowrap select-none outline-none",
    // only colour and a 1px press move; the focus ring is never transitioned
    "transition-[background-color,border-color,color,transform] duration-[var(--dur-micro)] ease-[var(--ease-out)]",
    "focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[var(--color-focus)]",
    "active:translate-y-px disabled:pointer-events-none disabled:opacity-45",
    "aria-invalid:border-bad aria-invalid:text-bad data-[state=done]:border-good data-[state=done]:text-good",
    "data-[loading=true]:cursor-progress",
    "[&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  ].join(" "),
  {
    variants: {
      variant: {
        default: "border-transparent bg-signal text-signal-ink hover:bg-[color-mix(in_oklch,var(--color-signal),var(--color-ink)_14%)]",
        outline: "border-rule-2 bg-paper text-ink hover:border-signal hover:text-signal",
        ghost: "border-transparent bg-transparent text-ink-2 hover:bg-paper-3 hover:text-ink",
        destructive: "border-bad/40 bg-paper text-bad hover:bg-bad-soft",
        link: "h-auto border-transparent px-0 text-signal underline-offset-4 hover:underline",
      },
      size: {
        default: "h-10 px-4 text-sm",
        sm: "h-8 px-3 text-sm",
        lg: "h-11 px-5 text-base",
        icon: "size-10",
        "icon-sm": "size-8",
      },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
)

type ButtonProps = ButtonPrimitive.Props & VariantProps<typeof buttonVariants> & { loading?: boolean }

function Button({ className, variant, size, loading = false, children, disabled, ...props }: ButtonProps) {
  return (
    <ButtonPrimitive
      data-slot="button"
      data-loading={loading || undefined}
      aria-busy={loading || undefined}
      disabled={disabled || loading}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    >
      {loading && <LoaderCircle aria-hidden className="animate-spin" />}
      {children}
    </ButtonPrimitive>
  )
}

export { Button, buttonVariants }
