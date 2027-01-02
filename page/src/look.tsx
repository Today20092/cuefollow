import { TextAlignCenterIcon, TextAlignStartIcon } from "lucide-react"
import { useEffect, useRef, useState } from "react"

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

const sample = parse(
  "## Your script\n\nThe words you **say** turn grey, and the text moves up by itself.\n\n[A note to you]"
)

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
  const timer = useRef(0)
  useEffect(() => () => clearTimeout(timer.current), [])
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
          clearTimeout(timer.current)
          setDrag(n)
          onSet(n)
        }}
        onValueCommit={() => {
          clearTimeout(timer.current)
          timer.current = window.setTimeout(() => setDrag(undefined), 600)
        }}
      />
    </Field>
  )
}

/** How the text looks on the prompter. */
export function LookPanel({
  look,
  rules,
  picture,
  set,
}: {
  look: Look
  rules: Rules
  /** Draw a sample. Without it, a larger picture is already beside the controls. */
  picture?: boolean
  set: (values: Partial<Look>) => void
}) {
  const reset = () =>
    set(
      Object.fromEntries(
        [...numbers, "font" as const, "align" as const].map((name) => [
          name,
          rules[name].default,
        ])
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
      {picture && (
        <Screen
          script={sample}
          at={5}
          look={look}
          role="img"
          aria-label="Sample of the text on the prompter"
        />
      )}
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
            <ToggleGroupItem value="left">
              <TextAlignStartIcon data-icon="inline-start" />
              Left
            </ToggleGroupItem>
            <ToggleGroupItem value="center">
              <TextAlignCenterIcon data-icon="inline-start" />
              Center
            </ToggleGroupItem>
          </ToggleGroup>
        </Field>
      </FieldGroup>
    </section>
  )
}
