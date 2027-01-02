// Run: node test/script.ts
import { deepEqual, equal } from "node:assert/strict"
import { formats, missed, parse, spoken } from "../src/script.ts"

const text = `# Name of the script
## One [smile] **two**
Hello[wave] *big* **wide world**, see [my site](https://a.b/c_d).
[a note alone]
  - first ✅ item
12. snake_case and __strong__
🎉
---
[look up] Last words.`
const script = parse(text)
deepEqual(
  spoken(script).join(" "),
  "Hello big wide world, see my site. first ✅ item snakecase and strong 🎉 Last words."
)
deepEqual(
  script.map((p) => [p.kind, p.marker, p.depth, p.first, p.count]),
  [
    ["heading", "", 0, 0, 0],
    ["note", "", 0, 0, 0],
    ["say", "", 0, 0, 7],
    ["note", "", 0, 7, 0],
    ["say", "•", 1, 7, 3],
    ["say", "12.", 0, 10, 3],
    ["say", "", 0, 13, 1],
    ["say", "", 0, 14, 2],
  ]
)
deepEqual(
  script.flatMap((p) => p.tokens.filter((t) => t.note).map((t) => t.text)),
  ["[smile]", "[wave]", "[a note alone]", "[look up]"]
)
deepEqual(script[2].tokens[3], { text: "wide", at: 2, bold: true })
deepEqual(missed("With three cameras, at noon.", "with two cameras at noon"), [
  false,
  true,
  false,
  false,
  false,
])

// The editor's formatting: what is hidden, and that hiding it leaves what the prompter shows.
const shows = (script: string) => {
  const hide = formats(script, 0, script.length).filter(
    (f) => f.is === "sign" || f.is === "bullet"
  )
  return [...script.matchAll(/[^]/g)]
    .filter((m) => !hide.some((f) => f.from <= m.index && m.index < f.to))
    .map((m) => m[0])
    .join("")
}
equal(
  shows(text),
  `Name of the script
One [smile] two
Hello[wave] big wide world, see my site.
[a note alone]
   first ✅ item
12. snake_case and strong
🎉
---
[look up] Last words.`
)
const what = (script: string, is: string) =>
  formats(script, 0, script.length)
    .filter((f) => f.is === is)
    .map((f) => script.slice(f.from, f.to))
deepEqual(what(text, "unsaid"), ["# Name of the script", "_", "---"])
deepEqual(what(text, "heading"), ["## One [smile] **two**"])
deepEqual(what("a [note\nover two] b", "note"), ["[note\nover two]"])
deepEqual(what("# Only a title", "heading"), ["# Only a title"])
deepEqual(what("**bold [n] more** 2 * 3", "bold"), ["**bold [n] more**"])
deepEqual(what("**bold** 2 * 3", "unsaid"), ["*"])
// Lines out of sight are left out.
equal(formats("## A\n**b**", 0, 3).length, 2)
console.log("ok")
