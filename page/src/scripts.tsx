import {
  AudioLinesIcon,
  CodeXmlIcon,
  EyeIcon,
  FilePenLineIcon,
  PencilLineIcon,
  PlusIcon,
  PowerIcon,
  ScrollTextIcon,
  Trash2Icon,
} from "lucide-react"
import { useCallback, useEffect, useMemo, useRef, useState } from "react"

import { run, type Look, type Rules, type ScriptInfo } from "@/api"
import { draft, load, remove, rename, save } from "@/drafts"
import { LookPanel } from "@/look"
import { Markdown } from "@/markdown"
import { Steps } from "@/pictures"
import { parse } from "@/script"
import { Screen } from "@/screen"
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
import { toast } from "@/components/ui/toast"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

const say = (e: unknown) =>
  toast.error(e instanceof Error ? e.message : "That did not work.")

const marks = [
  ["## Title", "starts a part"],
  ["[words]", "a note to you, not read"],
  ["**bold**", "stands out"],
  ["*italic*", "a softer voice"],
  ["- or 1.", "a list"],
]

const modes = [
  ["live", "Live", PencilLineIcon],
  ["source", "Source", CodeXmlIcon],
  ["preview", "Preview", EyeIcon],
] as const
type Mode = (typeof modes)[number][0]
const MODE = "editor-mode"

/** One script. It saves by itself a moment after you stop typing. */
function Editor({
  info,
  on,
  live,
  isNew,
  onRenamed,
  onDeleted,
  start,
  look,
  rules,
  set,
}: {
  info: ScriptInfo
  on: boolean
  /** The program answers. */
  live: boolean
  isNew: boolean
  onRenamed: (name: string) => void
  onDeleted: () => void
  start: (script: string) => Promise<boolean>
  look: Look
  rules?: Rules
  set: (values: Partial<Look>) => void
}) {
  const mine = draft(info.name)
  const [text, setText] = useState(mine.unsaved)
  const [state, setState] = useState<
    "saved" | "typing" | "conflict" | "failed"
  >(
    mine.conflict ? "conflict" : mine.unsaved === undefined ? "saved" : "typing"
  )
  const [name, setName] = useState(info.name)
  const [mode, setMode] = useState<Mode>(
    () => modes.find(([m]) => m === localStorage.getItem(MODE))?.[0] ?? "live"
  )
  const drawn = useMemo(
    () => (mode === "preview" ? parse(text ?? "") : []),
    [mode, text]
  )
  const loaded = useRef(mine.unsaved !== undefined)

  const show = useCallback(
    async (drop = false) => {
      const found = await load(info.name, drop)
      if (found !== undefined) setText(found)
      loaded.current = true
      if (draft(info.name).conflict) setState("conflict")
      else if (found !== undefined) setState("saved")
    },
    [info.name]
  )

  const keep = useCallback(
    async (force = false) => {
      const done = await save(info.name, force)
      const now = draft(info.name)
      setState(
        now.unsaved === undefined
          ? "saved"
          : now.conflict
            ? "conflict"
            : done
              ? "typing"
              : "failed"
      )
      return done
    },
    [info.name]
  )

  // Load at the start, and again when a file changes elsewhere and nothing here is unsaved.
  useEffect(() => {
    const now = draft(info.name)
    if (
      now.unsaved === undefined &&
      (!loaded.current || info.version !== now.disk)
    )
      void show().catch(say)
  }, [info.name, info.version, show])

  useEffect(() => {
    if (state !== "typing" && state !== "failed") return
    // An interval, because a second failure does not change the state.
    const timer = setInterval(
      () => void keep(),
      state === "typing" ? 700 : 3000
    )
    return () => clearInterval(timer)
  }, [state, text, keep])

  // Leaving the editor or the page keeps the last words.
  useEffect(() => {
    const leave = () => void save(info.name)
    window.addEventListener("pagehide", leave)
    return () => {
      window.removeEventListener("pagehide", leave)
      leave()
    }
  }, [info.name])

  const changeName = async () => {
    const to = name.trim()
    if (!to || to === info.name) return setName(info.name)
    try {
      await rename(info.name, to)
      onRenamed(to)
    } catch (e) {
      setName(info.name)
      say(e)
    }
  }

  return (
    <FieldGroup>
      <div className="flex flex-wrap items-end gap-2">
        <Field className="min-w-24 flex-1">
          <FieldLabel htmlFor="name">Name</FieldLabel>
          <Input
            id="name"
            autoFocus={isNew}
            onFocus={(e) => isNew && e.target.select()}
            value={name}
            onChange={(e) => setName(e.target.value)}
            onBlur={() => void changeName()}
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
            onClick={() => void keep().then(() => start(info.name))}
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
                  void remove(info.name).then(onDeleted, say)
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
              <Button size="sm" onClick={() => void keep(true)}>
                Keep mine
              </Button>
              <Button
                size="sm"
                variant="outline"
                onClick={() => void show(true).catch(say)}
              >
                Use the other one
              </Button>
            </span>
          </AlertDescription>
        </Alert>
      )}

      <div className="flex flex-col gap-3">
        <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
          <ToggleGroup
            aria-label="Show the script as"
            variant="outline"
            spacing={0}
            value={[mode]}
            onValueChange={(next) => {
              if (!next[0]) return
              setMode(next[0] as Mode)
              localStorage.setItem(MODE, next[0])
            }}
          >
            {modes.map(([value, label, Icon]) => (
              <ToggleGroupItem
                key={value}
                value={value}
                className="h-9 px-3! max-sm:px-2!"
              >
                <Icon data-icon="inline-start" />
                {label}
              </ToggleGroupItem>
            ))}
          </ToggleGroup>
          <span id="text-label" className="sr-only">
            Script
          </span>
          <span role="status" className="ml-auto text-sm text-muted-foreground">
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
        {/* Stays in the page, so that undo and the cursor are still there after a look at the preview. */}
        <div
          hidden={mode === "preview"}
          className="flex flex-col gap-3 [[hidden]]:hidden"
        >
          <div className="h-[max(20rem,calc(100dvh-23rem))] resize-y overflow-hidden rounded-lg border border-input focus-within:border-ring focus-within:ring-3 focus-within:ring-ring/50">
            {text !== undefined && (
              <Markdown
                value={text}
                live={mode !== "source"}
                aria-labelledby="text-label"
                aria-describedby="text-help"
                onChange={(now) => {
                  draft(info.name).unsaved = now
                  setText(now)
                  setState("typing")
                }}
              />
            )}
          </div>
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
        </div>
        {mode === "preview" && (
          <div className="grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
            <Screen
              script={drawn}
              at={0}
              look={look}
              tabIndex={0}
              role="region"
              aria-label="Preview of the script on the prompter"
            />
            {rules && <LookPanel look={look} rules={rules} set={set} />}
          </div>
        )}
      </div>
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
  start,
  look,
  rules,
  set,
}: {
  list?: ScriptInfo[]
  folder: string
  open?: ScriptInfo
  on: boolean
  live: boolean
  refresh: () => Promise<void>
  choose: (name?: string) => void
  start: (script: string) => Promise<boolean>
  look: Look
  rules?: Rules
  set: (values: Partial<Look>) => void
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

  // Words of a script that is no longer open, when saving them failed. A conflict waits for its owner.
  useEffect(() => {
    const timer = setInterval(() => {
      for (const { name } of list ?? [])
        if (
          name !== openName &&
          draft(name).unsaved !== undefined &&
          !draft(name).conflict
        )
          void save(name)
    }, 3000)
    return () => clearInterval(timer)
  }, [list, openName])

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
                  {s !== open && draft(s.name).unsaved !== undefined ? (
                    <span className="text-attention">Not saved</span>
                  ) : (
                    `${s.words} words`
                  )}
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
            start={start}
            look={look}
            rules={rules}
            set={set}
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
              <Steps
                steps={[
                  [FilePenLineIcon, "Write"],
                  [AudioLinesIcon, "Read out loud"],
                  [ScrollTextIcon, "It follows you"],
                ]}
              />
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
