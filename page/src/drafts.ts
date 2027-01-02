import { Refused, run, type ScriptText } from "./api.ts"

/**
 * The words of each script that are not in its file yet. They belong to the script and not to the editor,
 * so they are still there after another script was open.
 */
type Draft = {
  /** The version of the file that these words started from. */
  disk: string
  unsaved?: string
  /** The file changed somewhere else, and nobody has chosen yet. */
  conflict: boolean
  /** One request at a time, so that no answer meets a text it does not know. */
  queue: Promise<unknown>
}
const drafts = new Map<string, Draft>()

export function draft(name: string): Draft {
  let found = drafts.get(name)
  if (!found) {
    found = { disk: "", conflict: false, queue: Promise.resolve() }
    drafts.set(name, found)
  }
  return found
}

/** Closing the page now would lose words, also of a script that is not open. */
export const anyUnsaved = () =>
  [...drafts.values()].some((d) => d.unsaved !== undefined)

function next<T>(mine: Draft, work: () => Promise<T>): Promise<T> {
  const done = mine.queue.then(work)
  mine.queue = done.catch(() => {})
  return done
}

/** Write the words to the file. True when nothing is left to save. `force` replaces what somebody else wrote. */
export function save(name: string, force = false): Promise<boolean> {
  const mine = draft(name)
  return next(mine, async () => {
    for (let now = mine.unsaved; now !== undefined; now = mine.unsaved)
      try {
        const done = await run<{ version: string }>("save", {
          name,
          text: now,
          replace: true,
          typing: true,
          ...(force ? {} : { version: mine.disk }),
        })
        force = false
        mine.disk = done.version
        mine.conflict = false
        if (mine.unsaved === now) mine.unsaved = undefined
      } catch (e) {
        mine.conflict = e instanceof Refused && e.reason === "changed_elsewhere"
        return false
      }
    return true
  })
}

/**
 * The text of the file, or nothing when words typed here have to stay in sight. `drop` gives up the words that
 * are unsaved now, but not those typed while the file is on its way.
 */
export function load(name: string, drop = false): Promise<string | undefined> {
  const mine = draft(name)
  return next(mine, async () => {
    const before = mine.unsaved
    if (before !== undefined && !drop) return
    const file = await run<ScriptText>("read", { name })
    if (mine.unsaved !== before) {
      mine.conflict = file.version !== mine.disk
      return
    }
    mine.disk = file.version
    mine.unsaved = undefined
    mine.conflict = false
    return file.text
  })
}

/** Refused while words are unsaved: saving them later would bring the old name back. */
export async function rename(name: string, to: string) {
  if (!(await save(name)))
    throw new Error("Not renamed, because your last words are not saved yet.")
  await next(draft(name), () => run("rename", { name, to }))
  drafts.delete(name)
}

/** Unsaved words go only when the script is really gone. */
export async function remove(name: string) {
  const mine = draft(name)
  await next(mine, async () => {
    await run("delete", { name })
    mine.unsaved = undefined
  })
  drafts.delete(name)
}
