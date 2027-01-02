import {
  AudioLinesIcon,
  ChevronRightIcon,
  ChevronsDownIcon,
  MicIcon,
  MonitorIcon,
} from "lucide-react"
import { Fragment, type ReactNode } from "react"

import type { Look, Rules } from "@/api"
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

const steps = [
  { name: "mic", id: "mic", label: "Microphone", Icon: MicIcon },
  {
    name: "speech_model",
    id: "speech-model",
    label: "Speech model",
    Icon: AudioLinesIcon,
  },
  { name: "screen", id: "screen", label: "Screen", Icon: MonitorIcon },
] as const
export type Step = (typeof steps)[number]["name"]

const Arrow = () => (
  <ChevronRightIcon
    aria-hidden="true"
    className="mt-7 size-4 shrink-0 text-muted-foreground max-md:hidden"
  />
)

const Box = ({ children }: { children: ReactNode }) => (
  <div className="grid min-w-0 flex-1 grid-cols-[6.5rem_minmax(0,1fr)] items-center gap-x-2 gap-y-1.5 md:grid-cols-1">
    {children}
  </div>
)

/** What moves the text, and the way from there to the prompter. Trouble shows on the step where it is. */
export function Setup({
  look,
  rules,
  says,
  bad,
  help,
  refresh,
  set,
}: {
  look: Look
  rules: Rules
  says: Partial<Record<Step, string>>
  bad?: Step
  /** Say how to add a model. */
  help: boolean
  /** A screen, microphone or model file can be added later, so the lists are read again when opened. */
  refresh: () => void
  set: (values: Partial<Look>) => void
}) {
  const steady = look.scroll === "steady"
  return (
    <section
      aria-label="Scrolling and screen"
      className="flex flex-col gap-3 rounded-xl border bg-card p-3 md:flex-row md:items-start"
    >
      <div className="flex flex-wrap items-center gap-x-2 gap-y-1.5 md:flex-col md:items-start">
        <span id="scroll" className="h-5 w-26 text-sm font-medium">
          {rules.scroll.label}
        </span>
        <ToggleGroup
          aria-labelledby="scroll"
          aria-describedby={steady ? "steady" : undefined}
          variant="outline"
          spacing={0}
          value={[look.scroll]}
          onValueChange={(next) => next[0] && set({ scroll: next[0] })}
        >
          <ToggleGroupItem value="voice">
            <AudioLinesIcon
              data-icon="inline-start"
              className="max-[22rem]:hidden"
            />
            Your voice
          </ToggleGroupItem>
          <ToggleGroupItem value="steady">
            <ChevronsDownIcon
              data-icon="inline-start"
              className="max-[22rem]:hidden"
            />
            Steady
          </ToggleGroupItem>
        </ToggleGroup>
      </div>
      {steady && (
        <p
          id="steady"
          className="text-sm text-muted-foreground md:max-w-80 md:flex-1 md:self-center"
        >
          Moves by itself, at the speed you set under Read. No microphone, and
          no Last take.
        </p>
      )}
      {steps.map(({ name, id, label, Icon }) =>
        steady && name !== "screen" ? null : (
          <Fragment key={name}>
            <Arrow />
            <Box>
              <div className="flex h-5 min-w-0 items-center justify-between gap-x-2 text-sm max-md:h-auto max-md:flex-col max-md:items-start">
                <label
                  htmlFor={id}
                  className="flex shrink-0 items-center gap-1.5 font-medium"
                >
                  <Icon
                    aria-hidden="true"
                    className="size-4 text-muted-foreground max-md:hidden"
                  />
                  {label}
                </label>
                <span
                  role="status"
                  className={
                    name === bad
                      ? "font-medium text-destructive md:truncate"
                      : "text-muted-foreground max-md:text-xs md:truncate"
                  }
                >
                  {says[name]}
                </span>
              </div>
              <Select
                onOpenChange={(open) => open && refresh()}
                value={look[name]}
                onValueChange={(value) => value && set({ [name]: value })}
              >
                <SelectTrigger
                  id={id}
                  className="w-full min-w-0"
                  aria-invalid={name === bad || undefined}
                  aria-describedby={
                    name === "speech_model" && help
                      ? "speech-model-help"
                      : undefined
                  }
                >
                  <SelectValue className="block min-w-0 truncate" />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {rules[name].choices?.map((choice) => (
                      <SelectItem key={choice} value={choice}>
                        {choice}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
              {name === "speech_model" && help && (
                <p
                  id="speech-model-help"
                  className="text-xs text-muted-foreground max-md:col-span-2"
                >
                  Add a .gguf file to CueFollow\models.{" "}
                  <a
                    className="underline underline-offset-2 hover:text-foreground"
                    href="https://github.com/Today20092/cuefollow/blob/main/docs/models.md"
                    target="_blank"
                    rel="noreferrer"
                  >
                    How to add a model
                  </a>
                </p>
              )}
            </Box>
          </Fragment>
        )
      )}
    </section>
  )
}
