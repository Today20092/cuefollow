import { history, historyKeymap, standardKeymap } from "@codemirror/commands"
import { search, searchKeymap } from "@codemirror/search"
import { Annotation, Compartment, EditorState } from "@codemirror/state"
import {
  Decoration,
  EditorView,
  keymap,
  ViewPlugin,
  WidgetType,
  type DecorationSet,
  type ViewUpdate,
} from "@codemirror/view"
import { useEffect, useRef } from "react"

import { formats } from "@/script"

class Bullet extends WidgetType {
  override eq() {
    return true
  }
  toDOM() {
    const dot = document.createElement("span")
    dot.textContent = "•"
    return dot
  }
}
const bullet = Decoration.replace({ widget: new Bullet() })
const hidden = Decoration.replace({})
const looks = Object.fromEntries(
  ["unsaid", "note", "bold", "italic", "link", "sign"].map((name) => [
    name,
    Decoration.mark({ class: `md-${name}` }),
  ])
)
const heading = Decoration.line({ class: "md-heading" })

/** Formats the lines in sight. A sign shows only while the cursor is at the words it belongs to. */
function draw(view: EditorView): DecorationSet {
  const { doc, selection } = view.state
  const text = doc.toString()
  const near = ([from, to]: [number, number]) =>
    view.hasFocus && selection.ranges.some((r) => r.from <= to && r.to >= from)
  const found = []
  for (const sight of view.visibleRanges)
    for (const f of formats(text, sight.from, sight.to)) {
      if (f.is === "heading") {
        found.push(heading.range(f.from))
      } else if (f.is === "bullet" && !near(f.within!)) {
        found.push(bullet.range(f.from, f.to))
      } else if (f.is === "sign" && !near(f.within!)) {
        // A plugin may not hide a line break, and an address has none.
        found.push(hidden.range(f.from, f.to))
      } else if (f.from < f.to) {
        found.push(looks[f.is === "bullet" ? "sign" : f.is].range(f.from, f.to))
      }
    }
  return Decoration.set(found, true)
}

const live = ViewPlugin.fromClass(
  class {
    decorations: DecorationSet
    late = false
    constructor(view: EditorView) {
      this.decorations = draw(view)
    }
    update(u: ViewUpdate) {
      // Changing the text around words that an input method is still composing would end the composing.
      if (u.view.composing) {
        this.decorations = this.decorations.map(u.changes)
        this.late = true
      } else if (
        this.late ||
        u.docChanged ||
        u.viewportChanged ||
        u.selectionSet ||
        u.focusChanged
      ) {
        this.decorations = draw(u.view)
        this.late = false
      }
    }
  },
  {
    decorations: (p) => p.decorations,
    eventHandlers: {
      compositionend: (_, view) => void setTimeout(() => view.dispatch({}), 50),
    },
  }
)

const theme = EditorView.theme({
  "&": { height: "100%", fontSize: "1rem" },
  "&.cm-focused": { outline: "none" },
  ".cm-scroller": { fontFamily: "inherit", lineHeight: "1.65" },
  ".cm-content": {
    caretColor: "var(--foreground)",
    // A line of up to about 75 letters is easy to read.
    maxWidth: "44rem",
    marginInline: "auto",
    padding: "1rem",
  },
  ".cm-line": { padding: "0" },
  ".cm-panels": {
    backgroundColor: "var(--card)",
    color: "var(--foreground)",
    borderColor: "var(--border)",
  },
  ".cm-panel.cm-search": {
    fontSize: "0.875rem",
    padding: "0.5rem 2rem 0.5rem 0.5rem",
  },
  ".cm-textfield, .cm-button": {
    backgroundImage: "none",
    backgroundColor: "var(--background)",
    color: "inherit",
    border: "1px solid var(--border)",
    borderRadius: "0.375rem",
    fontSize: "inherit",
  },
  ".cm-searchMatch": {
    backgroundColor: "color-mix(in oklab, var(--attention) 25%, transparent)",
  },
  ".cm-searchMatch-selected": {
    backgroundColor: "color-mix(in oklab, var(--attention) 50%, transparent)",
  },
})

const fromOutside = Annotation.define<boolean>()

/** The script's text. `live` formats it in place; otherwise it is plain Markdown. The text itself never changes. */
export function Markdown({
  value,
  live: formatted,
  onChange,
  ...aria
}: {
  value: string
  live: boolean
  onChange: (text: string) => void
  "aria-labelledby": string
  "aria-describedby": string
}) {
  const box = useRef<HTMLDivElement>(null)
  const view = useRef<EditorView>(undefined)
  const mode = useRef(new Compartment())
  const known = useRef(value)
  const change = useRef(onChange)
  const first = useRef({ value, formatted, aria })
  useEffect(() => {
    change.current = onChange
  })

  useEffect(() => {
    const start = first.current
    const made = new EditorView({
      parent: box.current!,
      state: EditorState.create({
        doc: known.current,
        extensions: [
          history(),
          search({ top: true }),
          // Not Tab: it has to leave the editor for who uses the keyboard only.
          keymap.of([...searchKeymap, ...standardKeymap, ...historyKeymap]),
          EditorView.lineWrapping,
          EditorView.contentAttributes.of({
            id: "text",
            tabindex: "0",
            spellcheck: "true",
            autocorrect: "on",
            autocapitalize: "sentences",
            ...start.aria,
          }),
          theme,
          mode.current.of(start.formatted ? live : []),
          EditorView.updateListener.of((u) => {
            if (!u.docChanged) return
            known.current = u.state.doc.toString()
            if (!u.transactions.some((t) => t.annotation(fromOutside)))
              change.current(known.current)
          }),
        ],
      }),
    })
    view.current = made
    return () => made.destroy()
  }, [])

  useEffect(() => {
    view.current?.dispatch({
      effects: mode.current.reconfigure(formatted ? live : []),
    })
  }, [formatted])

  // The file changed somewhere else. Only the part that differs is replaced, so the cursor stays.
  useEffect(() => {
    const now = known.current
    if (value === now) return
    let from = 0
    const most = Math.min(now.length, value.length)
    while (from < most && now[from] === value[from]) from++
    let same = 0
    while (same < most - from && now.at(-1 - same) === value.at(-1 - same))
      same++
    view.current?.dispatch({
      changes: {
        from,
        to: now.length - same,
        insert: value.slice(from, value.length - same),
      },
      annotations: fromOutside.of(true),
    })
  }, [value])

  return <div ref={box} className={`h-full ${formatted ? "" : "font-mono"}`} />
}
