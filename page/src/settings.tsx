import {
  ClockIcon,
  HourglassIcon,
  KeyboardIcon,
  ListChecksIcon,
  StickyNoteIcon,
  TimerIcon,
} from "lucide-react"

import type { Look, Rules } from "@/api"
import { LookPanel } from "@/look"
import {
  Item,
  ItemActions,
  ItemContent,
  ItemDescription,
  ItemMedia,
  ItemTitle,
} from "@/components/ui/item"
import { Switch } from "@/components/ui/switch"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

/** What can be turned off, with its values for on and off. */
const features = [
  {
    name: "last_take",
    on: "on",
    off: "off",
    Icon: ListChecksIcon,
    does: "Shows which lines to record again. Off: new takes are not saved. Old takes stay. Steady scrolling saves none.",
  },
  {
    name: "timer",
    on: "show",
    off: "hide",
    Icon: TimerIcon,
    does: "How long you have been reading, in the corner of the prompter.",
  },
  {
    name: "time_left",
    on: "show",
    off: "hide",
    Icon: ClockIcon,
    does: "In the corner of the prompter while you read.",
  },
  {
    name: "notes",
    on: "show",
    off: "hide",
    Icon: StickyNoteIcon,
    does: "Your [words in brackets], small and orange on the prompter.",
  },
  {
    name: "shortcuts",
    on: "on",
    off: "off",
    Icon: KeyboardIcon,
    does: "Ctrl+Alt keys that work in any program while the prompter is on. Off: other programs can use them.",
  },
] as const

/** What is set once and then left alone. Microphone, speech model and screen are in `Setup`, above it. */
export function Settings({
  look,
  rules,
  live,
  set,
}: {
  look: Look
  rules: Rules
  live: boolean
  set: (values: Partial<Look>) => void
}) {
  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1fr)_24rem]">
      <section
        aria-labelledby="features"
        className="flex flex-col gap-1 rounded-xl border bg-card p-4"
      >
        <h2 id="features" className="font-medium">
          Features
        </h2>
        <ul className="divide-y">
          <li>
            <Item className="px-0 sm:flex-nowrap">
              <ItemMedia>
                <HourglassIcon aria-hidden="true" className="size-6" />
              </ItemMedia>
              <ItemContent>
                <ItemTitle id="countdown-label">
                  {rules.countdown.label}
                </ItemTitle>
                <ItemDescription className="line-clamp-none">
                  Counts down on the prompter each time you turn it on.
                </ItemDescription>
              </ItemContent>
              <ItemActions className="max-sm:w-full max-sm:pl-8.5">
                <ToggleGroup
                  aria-labelledby="countdown-label"
                  variant="outline"
                  spacing={0}
                  disabled={!live}
                  value={[look.countdown]}
                  onValueChange={(next) =>
                    next[0] && set({ countdown: next[0] })
                  }
                >
                  {rules.countdown.choices?.map((choice) => (
                    <ToggleGroupItem
                      key={choice}
                      value={choice}
                      className="min-w-10 capitalize"
                    >
                      {choice}
                    </ToggleGroupItem>
                  ))}
                </ToggleGroup>
              </ItemActions>
            </Item>
          </li>
          {features.map(({ name, on, off, Icon, does }) => (
            <li key={name}>
              <Item className="flex-nowrap px-0">
                <ItemMedia>
                  <Icon aria-hidden="true" className="size-6" />
                </ItemMedia>
                <ItemContent>
                  <ItemTitle id={`${name}-label`}>
                    {rules[name].label}
                  </ItemTitle>
                  <ItemDescription
                    id={`${name}-does`}
                    className="line-clamp-none"
                  >
                    {does}
                  </ItemDescription>
                </ItemContent>
                <ItemActions>
                  <Switch
                    aria-labelledby={`${name}-label`}
                    aria-describedby={`${name}-does`}
                    disabled={!live}
                    checked={look[name] === on}
                    onCheckedChange={(yes) => set({ [name]: yes ? on : off })}
                  />
                </ItemActions>
              </Item>
            </li>
          ))}
        </ul>
      </section>
      <LookPanel picture look={look} rules={rules} set={set} />
    </div>
  )
}
