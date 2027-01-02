import { useCallback, useEffect, useState } from "react"

import { run, type Look, type Rule } from "@/api"
import { Button } from "@/components/ui/button"
import {
  Card,
  CardAction,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"
import { Slider } from "@/components/ui/slider"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

type Act = (command: string, given?: Record<string, unknown>) => Promise<void>
type Rules = Record<keyof Look, Rule>
const numbers = ["size", "width", "spacing", "reading_line"] as const

/** A slider that follows the finger at once, and the prompter's own value otherwise. */
function Amount({
  rule,
  value,
  onSet,
}: {
  rule: Rule
  value: number
  onSet: (n: number) => void
}) {
  const [drag, setDrag] = useState<number>()
  const shown = drag ?? value
  return (
    <Field>
      <div className="flex justify-between gap-2">
        <span className="text-sm font-medium">{rule.label}</span>
        <span className="text-sm text-muted-foreground tabular-nums">
          {shown}
          {rule.unit?.startsWith("%") ? "%" : ` ${rule.unit}`}
        </span>
      </div>
      <Slider
        label={rule.label}
        min={rule.min}
        max={rule.max}
        value={[shown]}
        onValueChange={(next) => {
          const n = Array.isArray(next) ? next[0] : next
          setDrag(n)
          onSet(n)
        }}
        onValueCommit={() => window.setTimeout(() => setDrag(undefined), 600)}
      />
    </Field>
  )
}

export function LookCard({ look, act }: { look: Look; act: Act }) {
  const [rules, setRules] = useState<Rules>()
  // Also each time a list opens: a microphone or screen can be plugged in later.
  const refresh = useCallback(() => {
    run<{ settings: Rules }>("settings").then(
      (answer) => setRules(answer.settings),
      () => {} // The page already shows when the program has stopped.
    )
  }, [])
  useEffect(refresh, [refresh])
  if (!rules) return null

  const set = (values: Partial<Look>) => void act("set", { values })
  const reset = () =>
    act("set", {
      values: Object.fromEntries(
        Object.entries(rules)
          .filter(([name]) => name !== "mic" && name !== "screen")
          .map(([name, rule]) => [name, rule.default])
      ),
    })

  return (
    <div className="flex flex-col gap-6">
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Screen and microphone</h2>
          </CardTitle>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            <Field>
              <FieldLabel htmlFor="screen">Screen</FieldLabel>
              <Select
                onOpenChange={(open) => open && refresh()}
                value={look.screen}
                onValueChange={(screen) => screen && set({ screen })}
              >
                <SelectTrigger id="screen" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {rules.screen.choices?.map((screen) => (
                      <SelectItem key={screen} value={screen}>
                        {screen}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>
            <Field>
              <FieldLabel htmlFor="mic">Microphone</FieldLabel>
              <Select
                onOpenChange={(open) => open && refresh()}
                value={look.mic}
                onValueChange={(mic) => mic && set({ mic })}
              >
                <SelectTrigger id="mic" className="w-full">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectGroup>
                    {rules.mic.choices?.map((mic) => (
                      <SelectItem key={mic} value={mic}>
                        {mic}
                      </SelectItem>
                    ))}
                  </SelectGroup>
                </SelectContent>
              </Select>
            </Field>
          </FieldGroup>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>
            <h2>Look</h2>
          </CardTitle>
          <CardAction>
            <Button variant="ghost" size="sm" onClick={() => void reset()}>
              Reset
            </Button>
          </CardAction>
        </CardHeader>
        <CardContent>
          <FieldGroup>
            {numbers.map((name) => (
              <Amount
                key={name}
                rule={rules[name]}
                value={look[name]}
                onSet={(n) => set({ [name]: n })}
              />
            ))}
            <Field>
              <FieldLabel htmlFor="font">Font</FieldLabel>
              <Combobox
                value={look.font}
                onValueChange={(font) => font && set({ font })}
              >
                <ComboboxInput id="font" />
                <ComboboxContent>
                  <ComboboxEmpty>No font has that name.</ComboboxEmpty>
                  <ComboboxList>
                    {rules.font.choices?.map((font) => (
                      <ComboboxItem key={font} value={font} label={font}>
                        <span style={{ fontFamily: `"${font}", sans-serif` }}>
                          {font}
                        </span>
                      </ComboboxItem>
                    ))}
                  </ComboboxList>
                </ComboboxContent>
              </Combobox>
            </Field>
            <Field>
              <FieldLabel id="align">Align</FieldLabel>
              <ToggleGroup
                aria-labelledby="align"
                variant="outline"
                value={[look.align]}
                onValueChange={(next) => next[0] && set({ align: next[0] })}
              >
                <ToggleGroupItem value="left">Left</ToggleGroupItem>
                <ToggleGroupItem value="center">Center</ToggleGroupItem>
              </ToggleGroup>
            </Field>
            <Field>
              <FieldLabel id="time-left">Time left on the prompter</FieldLabel>
              <ToggleGroup
                aria-labelledby="time-left"
                variant="outline"
                value={[look.time_left]}
                onValueChange={(next) => next[0] && set({ time_left: next[0] })}
              >
                <ToggleGroupItem value="show">Show</ToggleGroupItem>
                <ToggleGroupItem value="hide">Hide</ToggleGroupItem>
              </ToggleGroup>
            </Field>
            <Field>
              <FieldLabel id="notes">{rules.notes.label}</FieldLabel>
              <ToggleGroup
                aria-labelledby="notes"
                variant="outline"
                value={[look.notes]}
                onValueChange={(next) => next[0] && set({ notes: next[0] })}
              >
                <ToggleGroupItem value="show">Show</ToggleGroupItem>
                <ToggleGroupItem value="hide">Hide</ToggleGroupItem>
              </ToggleGroup>
            </Field>
          </FieldGroup>
        </CardContent>
      </Card>
    </div>
  )
}
