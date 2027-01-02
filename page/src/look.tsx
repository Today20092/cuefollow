import { useMemo, useState } from "react"

import type { Look, Rule, Rules } from "@/api"
import { parse } from "@/script"
import { Screen } from "@/screen"
import { Button } from "@/components/ui/button"
import {
  Combobox,
  ComboboxContent,
  ComboboxEmpty,
  ComboboxInput,
  ComboboxItem,
  ComboboxList,
} from "@/components/ui/combobox"
import { Field, FieldGroup, FieldLabel } from "@/components/ui/field"
import { Slider } from "@/components/ui/slider"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

const numbers = ["size", "width", "spacing", "reading_line"] as const

const sample =
  "## Your script\n\nThe words you say turn grey, and the text moves up by itself."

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

/** How the text looks on the prompter, with the picture beside the controls. */
export function LookPanel({
  look,
  rules,
  text,
  set,
}: {
  look: Look
  rules: Rules
  text?: string
  set: (values: Partial<Look>) => void
}) {
  const script = useMemo(() => parse(text || sample), [text])
  const reset = () =>
    set(
      Object.fromEntries(
        Object.entries(rules)
          .filter(([name]) => !["screen", "mic", "speech_model"].includes(name))
          .map(([name, rule]) => [name, rule.default])
      )
    )

  return (
    <section
      aria-labelledby="look"
      className="flex flex-col gap-4 rounded-xl border bg-card p-4"
    >
      <div className="flex items-center justify-between">
        <h2 id="look" className="font-medium">
          Look
        </h2>
        <Button variant="ghost" size="sm" onClick={reset}>
          Reset
        </Button>
      </div>
      <Screen
        script={script}
        at={0}
        look={look}
        role="img"
        aria-label="Preview of the text on the prompter"
      />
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
    </section>
  )
}
