import {
  AudioLinesIcon,
  ChevronRightIcon,
  MicIcon,
  MonitorIcon,
} from "lucide-react"
import { Fragment } from "react"

import type { Look, Rules } from "@/api"
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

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

/** The way from the voice to the prompter. Trouble shows on the step where it is. */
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
  return (
    <section
      aria-label="Microphone, speech model and screen"
      className="flex flex-col gap-3 rounded-xl border bg-card p-3 sm:flex-row sm:items-start"
    >
      {steps.map(({ name, id, label, Icon }, i) => (
        <Fragment key={name}>
          {i > 0 && (
            <ChevronRightIcon
              aria-hidden="true"
              className="mt-7 size-4 shrink-0 text-muted-foreground max-sm:hidden"
            />
          )}
          <div className="grid min-w-0 flex-1 grid-cols-[6.5rem_minmax(0,1fr)] items-center gap-x-2 gap-y-1.5 sm:grid-cols-1">
            <div className="flex h-5 min-w-0 items-center justify-between gap-x-2 text-sm max-sm:h-auto max-sm:flex-col max-sm:items-start">
              <label
                htmlFor={id}
                className="flex shrink-0 items-center gap-1.5 font-medium"
              >
                <Icon
                  aria-hidden="true"
                  className="size-4 text-muted-foreground max-sm:hidden"
                />
                {label}
              </label>
              <span
                role="status"
                className={
                  name === bad
                    ? "font-medium text-destructive sm:truncate"
                    : "text-muted-foreground max-sm:text-xs sm:truncate"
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
                className="text-xs text-muted-foreground max-sm:col-span-2"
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
          </div>
        </Fragment>
      ))}
    </section>
  )
}
