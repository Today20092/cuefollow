import { PlusIcon, PowerIcon, Trash2Icon } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { Refused, run, type Act, type ScriptInfo, type ScriptText } from "@/api"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import {
  Field,
  FieldDescription,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field"
import {
  Empty,
  EmptyContent,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty"
import { Input } from "@/components/ui/input"
import { Textarea } from "@/components/ui/textarea"
import { toast } from "@/components/ui/toast"

const say = (e: unknown) =>
  toast.error(e instanceof Error ? e.message : "That did not work.")

const marks = [
  ["## Title", "starts a part"],
  ["[words]", "a note to you, not read"],
  ["**bold**", "stands out"],
  ["*italic*", "a softer voice"],
  ["- or 1.", "a list"],
]

/** One script. It saves by itself a moment after you stop typing. */
function Editor({
  info,
  on,
  live,
  isNew,
  onRenamed,
  onDeleted,
  act,
}: {
  info: ScriptInfo
  on: boolean
  /** The program answers. */
  live: boolean
  isNew: boolean
  onRenamed: (name: string) => void
  onDeleted: () => void
  act: Act
}) {
  const [text, setText] = useState<string>()
  const [state, setState] = useState<
    "saved" | "typing" | "conflict" | "failed"
  >("saved")
  const [name, setName] = useState(info.name)
  // What is on disk as far as this editor knows, and what still has to be written.
  const disk = useRef("")
  const unsaved = useRef<string>(undefined)
  const queue = useRef(Promise.resolve())

  const load = useCallback(async () => {
    const file = await run<ScriptText>("read", { name: info.name })
    disk.current = file.version
    unsaved.current = undefined
    setText(file.text)
    setState("saved")
  }, [info.name])

  const save = useCallback(
    (force = false) => {
      queue.current = queue.current.then(async () => {
        const now = unsaved.current
        if (now === undefined) return
        try {
          const done = await run<{ version: string }>("save", {
            name: info.name,
            text: now,
            replace: true,
            typing: true,
            ...(force ? {} : { version: disk.current }),
          })
          disk.current = done.version
          if (unsaved.current === now) {
            unsaved.current = undefined
            setState("saved")
          }
        } catch (e) {
          const conflict =
            e instanceof Refused && e.reason === "changed_elsewhere"
          setState(conflict ? "conflict" : "failed")
        }
      })
      return queue.current
    },
    [info.name]
  )

  // Load at the start, and again when a file changes elsewhere and nothing here is unsaved.
  useEffect(() => {
    if (info.version !== disk.current && unsaved.current === undefined)
      queue.current = queue.current.then(async () => {
        if (unsaved.current === undefined) await load().catch(say)
      })
  }, [info.version, load])

  useEffect(() => {
    if (state !== "typing" && state !== "failed") return
    // An interval, because a second failure does not change the state.
    const timer = setInterval(
      () => void save(),
      state === "typing" ? 700 : 3000
    )
    return () => clearInterval(timer)
  }, [state, text, save])

  // Leaving the editor or the page keeps the last words.
  useEffect(() => {
    const leave = () => void save()
    window.addEventListener("pagehide", leave)
    return () => {
      window.removeEventListener("pagehide", leave)
      leave()
    }
  }, [save])

  const rename = async () => {
    const to = name.trim()
    if (!to || to === info.name) return setName(info.name)
    try {
      await save()
      await run("rename", { name: info.name, to })
      onRenamed(to)
    } catch (e) {
      setName(info.name)
      say(e)
    }
  }

  return (
    <FieldGroup>
      <div className="flex flex-wrap items-end gap-2">
        <Field className="min-w-36 flex-1">
          <FieldLabel htmlFor="name">Name</FieldLabel>
          <Input
            id="name"
            autoFocus={isNew}
            onFocus={(e) => isNew && e.target.select()}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onBlur={() => void rename()}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.nativeEvent.isComposing)
                e.currentTarget.blur()
            }}
          />
        </Field>
        {live && info.on_prompter ? (
          <Badge className="mb-1.5 h-6 bg-live text-background">
            On prompter
          </Badge>
        ) : (
          <Button
            className="px-3.5"
            variant={live && on ? "outline" : "default"}
            disabled={!live}
            onClick={() =>
              void save().then(() => act("on", { script: info.name }))
            }
          >
            <PowerIcon data-icon="inline-start" />
            {live && on ? "Switch to this script" : "Turn on"}
          </Button>
        )}
        <AlertDialog>
          <AlertDialogTrigger
            render={
              <Button variant="ghost" size="icon" aria-label="Delete script" />
            }
          >
            <Trash2Icon />
          </AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader>
              <AlertDialogTitle>Delete “{info.name}”?</AlertDialogTitle>
              <AlertDialogDescription>
                A copy stays in the .history folder inside your scripts folder.
              </AlertDialogDescription>
            </AlertDialogHeader>
            <AlertDialogFooter>
              <AlertDialogCancel>Keep it</AlertDialogCancel>
              <AlertDialogAction
                variant="destructive"
                onClick={() => {
                  unsaved.current = undefined
                  void run("delete", { name: info.name })
                    .then(onDeleted)
                    .catch(say)
                }}
              >
                Delete
              </AlertDialogAction>
            </AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </div>

      {state === "conflict" && (
        <Alert variant="destructive">
          <AlertTitle>This script also changed somewhere else</AlertTitle>
          <AlertDescription className="flex flex-col gap-3">
            Your last words are not saved yet. If you keep yours, a copy of the
            other one stays in the .history folder.
            <span className="flex flex-wrap gap-2">
              <Button size="sm" onClick={() => void save(true)}>
                Keep mine
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => void load().catch(say)}
              >
                Use the other one
              </Button>
            </span>
          </AlertDescription>
        </Alert>
      )}

      <Field>
        <div className="flex justify-between gap-2">
          <FieldLabel htmlFor="text">Script</FieldLabel>
          <span role="status" className="text-sm text-muted-foreground">
            {
              {
                saved: "Saved",
                typing: "Saving…",
                conflict: "Not saved",
                failed: "Not saved. Trying again…",
              }[state]
            }
          </span>
        </div>
        <Textarea
          id="text"
          className="h-[max(20rem,calc(100dvh-26rem))] resize-y p-4 text-base leading-relaxed md:text-base"
          value={text ?? ""}
          disabled={text === undefined}
          aria-describedby="text-help"
          onChange={(e) => {
            unsaved.current = e.target.value
            setText(e.target.value)
            setState("typing")
          }}
        />
        <FieldDescription
          id="text-help"
          className="flex flex-wrap gap-x-5 gap-y-1"
        >
          {marks.map(([sign, does]) => (
            <span key={sign}>
              <code className="rounded-sm bg-muted px-1 py-0.5 text-foreground">
                {sign}
              </code>{" "}
              {does}
            </span>
          ))}
        </FieldDescription>
      </Field>
    </FieldGroup>
  )
}

/** The scripts, and the one that is open. */
export function Scripts({
  list,
  folder,
  open,
  on,
  live,
  refresh,
  choose,
  act,
}: {
  list?: ScriptInfo[]
  folder: string
  open?: ScriptInfo
  on: boolean
  live: boolean
  refresh: () => Promise<void>
  choose: (name?: string) => void
  act: Act
}) {
  const [added, setAdded] = useState<string>()
  const openRow = useRef<HTMLLIElement>(null)

  // Scroll the list only, never the page.
  const openName = open?.name
  useEffect(() => {
    const row = openRow.current
    const box = row?.parentElement
    if (!row || !box) return
    const top = row.offsetTop - box.offsetTop
    if (top < box.scrollTop) box.scrollTop = top
    else if (top + row.offsetHeight > box.scrollTop + box.clientHeight)
      box.scrollTop = top + row.offsetHeight - box.clientHeight
  }, [openName])

  const add = async () => {
    let name = "New script"
    for (
      let n = 2;
      list?.some((s) => s.name.toLowerCase() === name.toLowerCase());
      n++
    )
      name = `New script ${n}`
    try {
      await run("save", { name, text: "## Part 1\n\n" })
      await refresh()
      setAdded(name)
      choose(name)
    } catch (e) {
      say(e)
    }
  }

  return (
    <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 xl:grid-cols-[15rem_minmax(0,1fr)]">
      <section
        aria-labelledby="scripts"
        className="flex min-w-0 flex-col gap-2 rounded-xl border bg-card p-3"
      >
        <div className="flex min-h-9 items-center justify-between gap-2">
          <h2 id="scripts" className="font-medium">
            Scripts
          </h2>
          <Button variant="outline" size="sm" onClick={() => void add()}>
            <PlusIcon data-icon="inline-start" />
            New script
          </Button>
        </div>
        <ul className="-m-1 flex max-h-56 flex-col gap-0.5 overflow-y-auto p-1 empty:hidden xl:max-h-[calc(100dvh-22rem)]">
          {list?.map((s) => (
            <li key={s.name} ref={s === open ? openRow : undefined}>
              <Button
                variant={s === open ? "secondary" : "ghost"}
                className="h-auto w-full justify-start gap-2 px-2 py-2 text-left"
                aria-current={s === open || undefined}
                onClick={() => choose(s.name)}
              >
                <span
                  aria-hidden="true"
                  className={`size-2 shrink-0 rounded-full ${live && s.on_prompter ? "bg-live" : "bg-transparent"}`}
                />
                <span className="min-w-0 flex-1 truncate">{s.name}</span>
                <span className="shrink-0 text-xs text-muted-foreground tabular-nums">
                  {s.words} words
                </span>
              </Button>
            </li>
          ))}
        </ul>
        <p className="text-xs break-all text-muted-foreground">{folder}</p>
      </section>
      <div className="min-w-0 rounded-xl border bg-card p-4">
        {open ? (
          <Editor
            key={open.name}
            info={open}
            on={on}
            live={live}
            isNew={open.name === added}
            act={act}
            onRenamed={(name) => {
              choose(name)
              void refresh()
            }}
            onDeleted={() => {
              choose(undefined)
              void refresh()
            }}
          />
        ) : (
          list && (
            <Empty>
              <EmptyHeader>
                <EmptyTitle>No scripts yet</EmptyTitle>
                <EmptyDescription>
                  Write one here or paste your own words. It saves by itself.
                </EmptyDescription>
              </EmptyHeader>
              <EmptyContent>
                <Button onClick={() => void add()}>
                  <PlusIcon data-icon="inline-start" />
                  Write your first script
                </Button>
              </EmptyContent>
            </Empty>
          )
        )}
      </div>
    </div>
  )
}
