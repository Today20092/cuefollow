// Run: node test/script.ts
import { deepEqual } from "node:assert/strict"
import { missed, parse, spoken } from "../src/script.ts"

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
console.log("ok")
