import {
  CableIcon,
  CheckIcon,
  ChevronRightIcon,
  LaptopIcon,
  MicIcon,
  MonitorIcon,
  type LucideIcon,
} from "lucide-react"
import { Fragment } from "react"

const Arrow = () => (
  <ChevronRightIcon className="size-5 shrink-0 text-muted-foreground" />
)

/** What happens, one picture for each step. */
export const Steps = ({ steps }: { steps: [LucideIcon, string][] }) => (
  <ol className="flex items-start justify-center gap-0.5 sm:gap-4">
    {steps.map(([Icon, label], i) => (
      <Fragment key={label}>
        {i > 0 && (
          <li aria-hidden="true" className="mt-4 sm:mt-5">
            <Arrow />
          </li>
        )}
        <li className="flex w-18 flex-col items-center gap-2 text-center text-sm sm:w-28">
          <span className="grid size-13 place-items-center rounded-xl border bg-background sm:size-16">
            <Icon aria-hidden="true" className="size-7 sm:size-8" />
          </span>
          {label}
        </li>
      </Fragment>
    ))}
  </ol>
)

/** The computer, its cable, and the prompter in Display mode. The text beside it says the same. */
export const DisplayMode = () => (
  <div
    aria-hidden="true"
    className="flex flex-wrap items-center gap-2 py-1 text-foreground"
  >
    <LaptopIcon className="size-8" />
    <CableIcon className="size-5 text-muted-foreground" />
    <MonitorIcon className="size-8" />
    <Arrow />
    <span className="flex overflow-hidden rounded-lg border text-sm">
      <span className="flex items-center gap-1 bg-primary px-2.5 py-1 font-medium text-primary-foreground">
        <CheckIcon className="size-4" />
        Display
      </span>
      <span className="w-10 bg-muted" />
      <span className="w-10 border-l bg-muted" />
    </span>
  </div>
)

const Line = ({ wide }: { wide: string }) => (
  <span className={`h-2 rounded-full bg-input ${wide}`} />
)

/** A take with one line to read again. */
export const TakeWithMistake = () => (
  <div
    aria-hidden="true"
    className="flex w-56 flex-col gap-3 rounded-xl border bg-background p-4"
  >
    <span className="flex items-center gap-3">
      <CheckIcon className="size-4 shrink-0 text-live" />
      <Line wide="w-36" />
    </span>
    <span className="flex items-center gap-3">
      <MicIcon className="size-4 shrink-0 text-attention" />
      <Line wide="w-12" />
      <span className="-ml-1 h-2 w-9 rounded-full bg-attention" />
      <span className="-ml-1 h-2 w-10 rounded-full bg-input" />
    </span>
    <span className="flex items-center gap-3">
      <CheckIcon className="size-4 shrink-0 text-live" />
      <Line wide="w-28" />
    </span>
  </div>
)
