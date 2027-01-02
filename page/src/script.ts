/** A script's text as the prompter draws it. The rules are those of style.py and notes.py. */

/** `at`: how many spoken words of its paragraph come before it. */
export type Token = {
  text: string
  at: number
  note?: true
  bold?: true
  italic?: true
}
export type Paragraph = {
  kind: "heading" | "say" | "note"
  tokens: Token[]
  marker: string
  depth: number
  /** Number of its first spoken word in the whole script, and how many it has. */
  first: number
  count: number
}

const MARK = "\ua717" // Stands for a stage note, as in style.py.
const NOTE = /\[[^\]]*\]/g
const ITEM = /^((?:\ua717\s*)*)([-*+•]|\d{1,2}[.)])\s+(?=\S)/
const EMOJI = /\p{Emoji_Presentation}|[\u2000-\u2bff\u{1f000}-\u{1f2ff}]\ufe0f/u
const LOOKS: [RegExp, "bold" | "italic"][] = [
  [/\*\*(?=\S)(.+?)(?<=\S)\*\*/g, "bold"],
  [/__(?=\S)(.+?)(?<=\S)__/g, "bold"],
  [/\*(?=\S)(.+?)(?<=\S)\*/g, "italic"],
  [/(?<![\p{L}\p{N}_])_(?=\S)(.+?)(?<=\S)_(?![\p{L}\p{N}_])/gu, "italic"],
]

/** The words of a line without Markdown signs. The signs become \0, so places stay the same. */
function words(line: string): Omit<Token, "at">[] {
  const looks = { bold: new Set<number>(), italic: new Set<number>() }
  for (const [pattern, look] of LOOKS)
    for (const m of line.matchAll(pattern)) {
      for (let i = m.index; i < m.index + m[0].length; i++) looks[look].add(i)
      const sign = "\0".repeat((m[0].length - m[1].length) / 2)
      line =
        line.slice(0, m.index) +
        sign +
        m[1] +
        sign +
        line.slice(m.index + m[0].length)
    }
  const found: Omit<Token, "at">[] = []
  for (const m of line.matchAll(/\S+/g)) {
    const kept = [...m[0].matchAll(/[^\0*_`]/g)]
    if (!kept.length) continue
    const at = m.index + kept[0].index
    found.push({
      text: kept.map((k) => k[0]).join(""),
      ...(looks.bold.has(at) && { bold: true }),
      ...(looks.italic.has(at) && { italic: true }),
    })
  }
  return found
}

export function parse(script: string): Paragraph[] {
  let text = script.replace(/\[([^\]]+)\]\([^)\s]+\)/g, "$1")
  const notes = (text.match(NOTE) ?? []).map((n) => n.replace(/[*_`]/g, ""))
  text = text
    .replace(NOTE, MARK)
    .replace(/^([ \t]*\ua717[ \t\ua717]*)(?=#)/gm, "$1\n")
    // A heading takes no notes: they go on the next line.
    .replace(
      /^[ \t]*#.*$/gm,
      (line) =>
        line.replaceAll(MARK, "") +
        `\n${MARK}`.repeat(line.split(MARK).length - 1)
    )
  // Then "# Title" names the script, not a part.
  if (/^## /m.test(text)) text = text.replace(/^# .*$/gm, "")

  const found: Paragraph[] = []
  let first = 0
  for (const full of text.split(/\r\n|\r|\n/)) {
    let line = full.trim()
    const base = { marker: "", depth: 0, first, count: 0 }
    if (line.startsWith("#")) {
      const tokens = words(line.replace(/^[# ]+/, "")).map((w) => ({
        ...w,
        at: 0,
      }))
      found.push({ ...base, kind: "heading", tokens })
      continue
    }
    const plain = line.replaceAll(MARK, "")
    const said = /[\p{L}\p{N}_]/u.test(plain) || EMOJI.test(plain)
    if (!said && plain === line) continue
    const item = said && ITEM.exec(line)
    if (item) {
      base.marker = /\d/.test(item[2]) ? item[2] : "•"
      line = item[1] + line.slice(item[0].length)
      const space = /^\s*/.exec(full)![0].replace(/\t/g, "    ").length
      base.depth = Math.min(3, Math.floor(space / 2))
    }
    const tokens: Token[] = []
    for (const word of words(line)) {
      for (let n = word.text.split(MARK).length; n > 1; n--)
        tokens.push({ text: notes.shift() ?? "", at: base.count, note: true })
      const rest = word.text.replaceAll(MARK, "")
      if (said && rest) {
        tokens.push({ ...word, text: rest, at: base.count++ })
      }
    }
    found.push({ ...base, kind: said ? "say" : "note", tokens })
    first += base.count
  }
  return found
}

/** Every spoken word, in the order in which the prompter counts them. */
export const spoken = (script: Paragraph[]) =>
  script
    .filter((p) => p.kind === "say")
    .flatMap((p) => p.tokens.filter((t) => !t.note).map((t) => t.text))

/**
 * Which words of a line were not heard, by the longest run they share in order.
 * `heard` comes in small letters without signs.
 */
export function missed(line: string, heard: string): boolean[] {
  const plain = (w: string) => w.toLowerCase().replace(/[^\p{L}\p{N}_]/gu, "")
  const a = line.split(/\s+/).map(plain)
  const b = heard.split(/\s+/).map(plain)
  const best = a.map(() => b.map(() => 0)).concat([b.map(() => 0)])
  const at = (i: number, j: number) => best[i]?.[j] ?? 0
  for (let i = a.length - 1; i >= 0; i--)
    for (let j = b.length - 1; j >= 0; j--)
      best[i][j] =
        a[i] === b[j]
          ? at(i + 1, j + 1) + 1
          : Math.max(at(i + 1, j), at(i, j + 1))
  const out = a.map((w) => w !== "")
  for (let i = 0, j = 0; i < a.length && j < b.length;)
    if (a[i] === b[j]) {
      out[i++] = false
      j++
    } else if (at(i + 1, j) >= at(i, j + 1)) i++
    else j++
  return out
}

/** What a piece of the script's text is, for the editor. Places are in the text as it is written. */
export type Format = {
  from: number
  to: number
  /**
   * `sign` is Markdown that the prompter does not show. `within` is the part of the text it belongs to.
   * `unsaid` is text the prompter leaves out.
   */
  is:
    | "heading"
    | "unsaid"
    | "note"
    | "bold"
    | "italic"
    | "link"
    | "sign"
    | "bullet"
  within?: [number, number]
}

/** Links and stage notes can run over several lines, so they are found in the whole text, once. */
function flat(text: string) {
  const found: Format[] = []
  const gone = (n: number) => "\0".repeat(n)
  let plain = text.replace(
    /\[([^\]]+)\]\([^)\s]+\)/g,
    (all: string, words: string, from: number) => {
      const to = from + all.length
      const end = from + 1 + words.length
      const within: [number, number] = [from, to]
      found.push(
        { from: from + 1, to: end, is: "link" },
        { from, to: from + 1, is: "sign", within },
        { from: end, to, is: "sign", within }
      )
      return gone(1) + words + gone(to - end)
    }
  )
  plain = plain.replace(NOTE, (note: string, from: number) => {
    found.push({ from, to: from + note.length, is: "note" })
    return note.replace(/[^\n]/g, MARK)
  })
  return { plain, found, parts: /^## /m.test(plain) }
}

let last: { text: string } & ReturnType<typeof flat> = { text: "", ...flat("") }

/** How the lines between two places look. The same rules as `parse`, without changing a letter. */
export function formats(text: string, start: number, end: number): Format[] {
  if (last.text !== text) last = { text, ...flat(text) }
  const { plain, parts } = last
  const found = last.found.filter((f) => f.from < end && f.to > start)
  let at = plain.lastIndexOf("\n", start - 1) + 1
  while (at <= end && at <= plain.length) {
    const stop = plain.indexOf("\n", at)
    const next = stop < 0 ? plain.length : stop
    let line = plain.slice(at, next)
    const whole: [number, number] = [at, next]
    const head = /^[\s\ua717]*?(#[# ]*)/.exec(line)
    const item = ITEM.exec(line.trimStart())
    const said = line.replace(/[\ua717\0]/g, "")
    if (head) {
      const from = at + head[0].length - head[1].length
      const is = parts && line.startsWith("# ") ? "unsaid" : "heading"
      found.push(
        { from: at, to: next, is },
        { from, to: from + head[1].length, is: "sign", within: whole }
      )
    } else if (!/[\p{L}\p{N}_]/u.test(said) && !EMOJI.test(said)) {
      if (said.trim()) found.push({ from: at, to: next, is: "unsaid" })
      at = next + 1
      continue
    } else if (item && !/\d/.test(item[2])) {
      const from = at + line.length - line.trimStart().length + item[1].length
      found.push({ from, to: from + 1, is: "bullet", within: [from, from + 2] })
      line = line.slice(0, from - at) + "\0" + line.slice(from - at + 1)
    }
    for (const [pattern, is] of LOOKS)
      for (const m of line.matchAll(pattern)) {
        const from = at + m.index
        const to = from + m[0].length
        const n = (m[0].length - m[1].length) / 2
        const within: [number, number] = [from, to]
        if (!head) found.push({ from, to, is })
        found.push(
          { from, to: from + n, is: "sign", within },
          { from: to - n, to, is: "sign", within }
        )
        line =
          line.slice(0, m.index) +
          "\0".repeat(n) +
          m[1] +
          "\0".repeat(n) +
          line.slice(m.index + m[0].length)
      }
    // Signs without a partner: the prompter leaves them out. They stay in sight, so nobody wonders.
    for (const m of line.matchAll(/[*_`]+/g))
      found.push({
        from: at + m.index,
        to: at + m.index + m[0].length,
        is: "unsaid",
      })
    at = next + 1
  }
  return found
}
