// Run: node test/drafts.ts
// Words that are not saved yet must survive every way in which saving can go wrong.
import { equal, rejects } from "node:assert/strict"
import { anyUnsaved, draft, load, remove, rename, save } from "../src/drafts.ts"

const files: Record<string, { text: string; version: number }> = {}
let broken = ""
let during = () => {}
globalThis.fetch = async (_, request) => {
  const r = JSON.parse(request?.body as string)
  const file = files[r.name]
  const answer = (() => {
    if (broken === r.command)
      return { ok: false, reason: "failed", message: "No." }
    if (r.command === "read")
      return { ok: true, text: file.text, version: String(file.version) }
    if (r.command === "save") {
      if (r.version !== undefined && r.version !== String(file.version))
        return { ok: false, reason: "changed_elsewhere", message: "No." }
      files[r.name] = { text: r.text, version: file.version + 1 }
      return { ok: true, version: String(file.version + 1) }
    }
    if (r.command === "rename") files[r.to] = file
    delete files[r.name]
    return { ok: true }
  })()
  during()
  during = () => {}
  return new Response(JSON.stringify(answer))
}
const fresh = async (name: string) => {
  files[name] = { text: "old", version: 1 }
  await load(name)
}
const elsewhere = (name: string) =>
  (files[name] = { text: "theirs", version: 50 })

// A conflict keeps the words until the owner chooses.
await fresh("A")
draft("A").unsaved = "mine"
elsewhere("A")
equal(await save("A"), false)
equal(draft("A").conflict, true)
equal(await load("A"), undefined)
equal(draft("A").unsaved, "mine")
equal(anyUnsaved(), true)
await rejects(rename("A", "B"))
equal(files.B, undefined)
equal(files.A.text, "theirs")
equal(await save("A", true), true)
equal(files.A.text, "mine")
equal(anyUnsaved(), false)

// Words typed while a changed file is on its way are a conflict, not lost.
elsewhere("A")
during = () => (draft("A").unsaved = "typed")
equal(await load("A"), undefined)
equal(draft("A").unsaved, "typed")
equal(draft("A").conflict, true)
// The same when the owner gives up older words.
during = () => (draft("A").unsaved = "typed more")
equal(await load("A", true), undefined)
equal(draft("A").unsaved, "typed more")
equal(await load("A", true), "theirs")
equal(draft("A").unsaved, undefined)

// Words typed while others are being saved are saved too.
draft("A").unsaved = "one"
during = () => (draft("A").unsaved = "one two")
equal(await save("A"), true)
equal(files.A.text, "one two")

// A delete that fails loses nothing. One that works cannot be undone by a late save.
draft("A").unsaved = "three"
broken = "delete"
await rejects(remove("A"))
equal(draft("A").unsaved, "three")
broken = ""
await Promise.all([remove("A"), save("A")])
equal(files.A, undefined)
console.log("ok")
