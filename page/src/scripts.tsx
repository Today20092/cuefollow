import { PlusIcon, Trash2Icon } from "lucide-react"
import { useCallback, useEffect, useRef, useState } from "react"

import { Refused, run, type ScriptInfo, type ScriptText } from "@/api"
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
  Card,
  CardAction,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"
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

type Act = (command: string, given?: Record<string, unknown>) => Promise<void>
const say = (e: unknown) =>
  toast.error(e instanceof Error ? e.message : "That did not work.")

/** One script. It saves by itself a moment after you stop typing. */
function Editor({
  info,
  current,
  isNew,
  onRenamed,
  onDeleted,
  act,
}: {
  info: ScriptInfo
  current: string | null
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
        <Field className="min-w-48 flex-1">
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
        {/* The script already on the prompter has Turn on and Turn off above. */}
        {info.name !== current && (
          <Button
            variant={current ? "outline" : "default"}
            onClick={() =>
              void save().then(() => act("on", { script: info.name }))
            }
          >
            Show on prompter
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
          className="h-[55vh] resize-y leading-relaxed"
          value={text ?? ""}
          disabled={text === undefined}
          aria-describedby="text-help"
          onChange={(e) => {
            unsaved.current = e.target.value
            setText(e.target.value)
            setState("typing")
          }}
        />
        <FieldDescription id="text-help">
          Start a line with ## for a new part, or with 1. or - for a list.
          **Bold** and *italic* work, and so do emoji 🙂. [Words in brackets]
          are notes to you, not words to say.
        </FieldDescription>
      </Field>
    </FieldGroup>
  )
}

export function Scripts({
  current,
  act,
}: {
  current: string | null
  act: Act
}) {
  const [list, setList] = useState<ScriptInfo[]>()
  const [folder, setFolder] = useState("")
  const [chosen, setChosen] = useState<string>()
  const [added, setAdded] = useState<string>()
  const openRow = useRef<HTMLLIElement>(null)

  const refresh = useCallback(async () => {
    try {
      const answer = await run<{ folder: string; scripts: ScriptInfo[] }>(
        "scripts"
      )
      setList(answer.scripts)
      setFolder(answer.folder)
    } catch {
      // The page already shows when the program has stopped.
    }
  }, [])
  useEffect(() => {
    let timer = 0
    const poll = async () => {
      if (!document.hidden) await refresh()
      timer = window.setTimeout(() => void poll(), 2000)
    }
    void poll()
    return () => clearTimeout(timer)
  }, [refresh])

  const open =
    list?.find((s) => s.name === chosen) ??
    list?.find((s) => s.name === current) ??
    list?.[0]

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
      setChosen(name)
    } catch (e) {
      say(e)
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Scripts</h2>
        </CardTitle>
        <CardDescription className="break-all">{folder}</CardDescription>
        <CardAction>
          <Button variant="outline" size="sm" onClick={() => void add()}>
            <PlusIcon data-icon="inline-start" />
            New script
          </Button>
        </CardAction>
      </CardHeader>
      <CardContent className="flex flex-col gap-6">
        <ul className="-m-1 flex max-h-64 flex-col gap-1 overflow-y-auto p-1 empty:hidden">
          {list?.map((s) => (
            <li key={s.name} ref={s === open ? openRow : undefined}>
              <Button
                variant={s === open ? "secondary" : "ghost"}
                className="h-auto w-full justify-start gap-3 py-2"
                aria-current={s === open || undefined}
                onClick={() => setChosen(s.name)}
              >
                <span className="min-w-0 truncate">{s.name}</span>
                {s.on_prompter && <Badge>On prompter</Badge>}
                <span className="ml-auto shrink-0 text-muted-foreground tabular-nums">
                  {s.words} words
                </span>
              </Button>
            </li>
          ))}
        </ul>
        {open ? (
          <Editor
            key={open.name}
            info={open}
            current={current}
            isNew={open.name === added}
            act={act}
            onRenamed={(name) => {
              setChosen(name)
              void refresh()
            }}
            onDeleted={() => {
              setChosen(undefined)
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
      </CardContent>
    </Card>
  )
}
