import { cn } from "cn"
import { memo, useEffect, useRef } from "react"

import type { Look } from "@/api"
import type { Paragraph } from "@/script"

// The size the prompter draws for. Everything here is a share of this width.
const WIDTH = 1024
const part = (pixels: number) => `${(100 * pixels) / WIDTH}cqw`

/** One paragraph. `at` counts words of this paragraph only, so the others stay as they are. */
const Words = memo(function Words({
  of,
  at,
  size,
  notes,
}: {
  of: Paragraph
  at: number
  size: number
  notes: boolean
}) {
  const small = { fontSize: part(Math.max(20, size / 2)) }
  if (of.kind === "heading")
    return (
      <p style={small} className="pt-[0.6em] pb-[0.3em] text-[#5fa8ff]">
        {of.tokens.map((t) => t.text).join(" ")}
      </p>
    )
  if (of.kind === "note" && !notes) return null
  return (
    <p
      style={{ paddingInlineStart: part(of.depth * size) }}
      className="mb-[0.33em]"
    >
      {of.marker && (
        <span className={at > 0 ? "text-[#7a7a7a]" : ""}>{of.marker} </span>
      )}
      {of.tokens.map((token, i) => {
        if (token.note)
          return notes ? (
            <span
              key={i}
              style={small}
              className={cn(
                "italic",
                token.at < at ? "text-[#9a6d3e]" : "text-[#ffa94d]"
              )}
            >
              {token.text}{" "}
            </span>
          ) : null
        const said = token.at < at
        return (
          <span
            key={i}
            data-now={token.at === at || undefined}
            className={cn(
              said ? "text-[#7a7a7a]" : token.bold && "text-[#ffe066]",
              token.bold && "font-bold",
              token.italic && "italic"
            )}
          >
            {token.text}{" "}
          </span>
        )
      })}
    </p>
  )
})

/** The prompter's screen, drawn from the script and the look: same words in a row, same colours.
 *  Words already said are a little lighter here: this is small, and the prompter is not. */
export function Screen({
  script,
  at,
  look,
  className,
  ...props
}: {
  script: Paragraph[]
  at: number
  look: Look
} & React.ComponentProps<"div">) {
  const box = useRef<HTMLDivElement>(null)
  const touched = useRef(-Infinity)

  // Keep the word being read at the reading height, unless someone is looking around by hand.
  useEffect(() => {
    const move = () => {
      const view = box.current
      if (!view || performance.now() - touched.current < 4000) return
      const word = view.querySelector<HTMLElement>("[data-now]")
      view.scrollTop = word
        ? word.offsetTop - (view.clientHeight * look.reading_line) / 100
        : at > 0
          ? view.scrollHeight
          : 0
    }
    move()
    const watch = new ResizeObserver(move)
    if (box.current) watch.observe(box.current)
    return () => watch.disconnect()
  }, [script, at, look])

  const touch = () => (touched.current = performance.now())
  return (
    <div className={cn("@container", className)}>
      <div
        ref={box}
        onWheel={touch}
        onTouchMove={touch}
        onKeyDown={touch}
        className={cn(
          "relative aspect-[1024/600] [scrollbar-width:none] rounded-lg bg-black text-white outline-none focus-visible:ring-3 focus-visible:ring-ring motion-safe:scroll-smooth",
          props.role === "img" ? "overflow-hidden" : "overflow-y-auto"
        )}
        {...props}
      >
        <div
          className="mx-auto"
          style={{
            width: `${look.width}%`,
            fontFamily: `"${look.font}", sans-serif`,
            fontSize: part(look.size),
            lineHeight: look.spacing / 100,
            textAlign: look.align === "center" ? "center" : "left",
            paddingTop: part(6 * look.reading_line),
            paddingBottom: part(600),
          }}
        >
          {script.map((p, i) => (
            <Words
              key={i}
              of={p}
              at={Math.max(-1, Math.min(at - p.first, p.count))}
              size={look.size}
              notes={look.notes === "show"}
            />
          ))}
        </div>
      </div>
    </div>
  )
}
