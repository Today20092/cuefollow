import { PauseIcon, PlayIcon, PowerIcon } from "lucide-react"
import { useCallback, useEffect, useState } from "react"

import type { Status } from "@/api"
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
} from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"

type Seen = Pick<
  Status,
  | "on"
  | "script"
  | "part"
  | "word"
  | "words"
  | "next_words"
  | "left_words"
  | "paused"
  | "problem"
>
type Given = { unit: string; by: number }

const STORED = "phone-key"

/** The key arrives after #. Keep it, and take it out of the address bar. */
function takeKey() {
  const given = location.hash.slice(1)
  if (given) {
    localStorage.setItem(STORED, given)
    history.replaceState(null, "", location.pathname)
  }
  return localStorage.getItem(STORED) ?? ""
}

const big =
  "h-auto min-h-14 touch-manipulation whitespace-normal text-base active:scale-95"

export function Remote() {
  const [status, setStatus] = useState<Seen>()
  const [trouble, setTrouble] = useState<"" | "lost" | "key">("")
  const [tapped, setTapped] = useState("")
  const [sure, setSure] = useState<{ title: string; yes: () => void }>()

  const send = useCallback(async (command: string, given?: Given) => {
    try {
      const reply = await fetch("/api", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Key": takeKey() },
        body: JSON.stringify({ command, ...given }),
        signal: AbortSignal.timeout(4000),
      })
      if (reply.status === 403) return setTrouble("key")
      if (!reply.ok) return setTrouble("lost")
      const answer = await reply.json()
      setTrouble("")
      if (answer.ok) setStatus(answer)
      else setTapped(answer.message)
    } catch {
      setTrouble("lost")
    }
  }, [])

  useEffect(() => {
    let timer = 0
    let stopped = false
    const poll = async () => {
      if (!document.hidden) await send("status")
      if (!stopped) timer = window.setTimeout(() => void poll(), 500)
    }
    void poll()
    return () => {
      stopped = true
      clearTimeout(timer)
    }
  }, [send])

  const tap = (label: string, command: string, given?: Given) => {
    setTapped(`${label}…`)
    navigator.vibrate?.(30)
    void send(command, given).then(() =>
      setTapped((now) => (now === `${label}…` ? `${label}: sent` : now))
    )
  }

  const off = !status?.on
  const still = off || !!trouble
  const deaf = status?.on && status.problem && status.problem !== "Loading…"
  const move = (label: string, unit: string, by: number) => (
    <Button
      variant="outline"
      className={big}
      disabled={still}
      onClick={() => tap(label, "move", { unit, by })}
    >
      {label}
    </Button>
  )

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-3 p-4">
      <h1 className="sr-only">Prompter remote</h1>
      <header className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-lg font-semibold">
            {status ? (status.script ?? "No script chosen") : "Connecting…"}
          </p>
          <p className="truncate text-sm text-muted-foreground">
            {status?.part
              ? `${status.part.title} (part ${status.part.number} of ${status.part.of})`
              : "Prompter remote"}
          </p>
        </div>
        {!off && (
          <Button
            variant="destructive"
            className="h-11 shrink-0 touch-manipulation px-3 text-base"
            disabled={!!trouble}
            onClick={() =>
              setSure({
                title: "Turn the prompter off?",
                yes: () => tap("Turn off", "off"),
              })
            }
          >
            <PowerIcon />
            Turn off
          </Button>
        )}
      </header>

      {/* Trouble takes the place of the words, so no button moves under a thumb. */}
      <section
        aria-label="Next words"
        className="flex min-h-40 flex-1 flex-col justify-center rounded-xl bg-black p-4 text-white"
      >
        {trouble ? (
          <Alert variant="destructive">
            <AlertTitle>
              {trouble === "key"
                ? "This link does not work"
                : "Connection lost"}
            </AlertTitle>
            <AlertDescription>
              {trouble === "key"
                ? "Get a new link on the computer."
                : "Trying again. If you turned the phone link off, get a new one on the computer."}
            </AlertDescription>
          </Alert>
        ) : deaf ? (
          <Alert variant="destructive">
            <AlertTitle>It cannot hear you</AlertTitle>
            <AlertDescription>{status.problem}</AlertDescription>
          </Alert>
        ) : (
          <p
            className={`line-clamp-5 text-3xl leading-snug font-medium ${off || status.paused ? "text-white/70" : ""}`}
          >
            {!status
              ? ""
              : off
                ? status.script
                  ? "The prompter is off."
                  : "Choose a script on the computer first."
                : status.problem === "Loading…"
                  ? "Getting ready…"
                  : status.next_words || "The end"}
          </p>
        )}
      </section>

      <div className="flex flex-col gap-1.5">
        <Progress
          aria-label="Script read"
          value={status?.words ? (100 * status.word) / status.words : 0}
        />
        <div className="flex min-h-5 justify-between gap-3 text-sm text-muted-foreground">
          <span role="status" className="truncate">
            {tapped}
          </span>
          <span className="shrink-0 tabular-nums">
            {status?.left_words ||
              (status?.words ? `${status.word} of ${status.words} words` : "")}
          </span>
        </div>
      </div>

      <Button
        className={`${big} min-h-28 text-2xl [&_svg:not([class*='size-'])]:size-7`}
        disabled={!status?.script || !!trouble}
        onClick={() =>
          off
            ? tap("Turn on", "on")
            : status.paused
              ? tap("Continue", "resume")
              : tap("Pause", "pause")
        }
      >
        {off ? <PowerIcon /> : status.paused ? <PlayIcon /> : <PauseIcon />}
        {off ? "Turn on" : status.paused ? "Continue" : "Pause"}
      </Button>
      {/* Kept while off, so the big button stays where it is. */}
      <div className={`grid grid-cols-2 gap-3 ${off ? "invisible" : ""}`}>
        {move("Back a paragraph", "paragraph", -1)}
        {move("Restart part", "part", -1)}
        {move("Next part", "part", 1)}
        <Button
          variant="outline"
          className={big}
          disabled={still}
          onClick={() =>
            setSure({
              title: "Start over from the top?",
              yes: () =>
                tap("Start over", "move", { unit: "line", by: -10_000 }),
            })
          }
        >
          Start over
        </Button>
      </div>

      <AlertDialog
        open={!!sure}
        onOpenChange={(open) => !open && setSure(undefined)}
      >
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>{sure?.title}</AlertDialogTitle>
            <AlertDialogDescription>
              A wrong tap can spoil a recording.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel className={big}>No</AlertDialogCancel>
            <AlertDialogAction
              className={big}
              onClick={() => {
                sure?.yes()
                setSure(undefined)
              }}
            >
              Yes
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </main>
  )
}
