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
      <section className="flex flex-col gap-2">
        <p className="truncate text-lg font-semibold">
          {status ? (status.script ?? "No script chosen") : "Connecting…"}
        </p>
        <div className="flex justify-between gap-3 text-sm text-muted-foreground">
          <span className="truncate">
            {status?.part
              ? `${status.part.title} (part ${status.part.number} of ${status.part.of})`
              : "Progress"}
          </span>
          <span className="shrink-0 tabular-nums">
            {status?.left_words ||
              `${status?.word ?? 0} of ${status?.words ?? 0} words`}
          </span>
        </div>
        <Progress
          aria-label="Script read"
          value={status?.words ? (100 * status.word) / status.words : 0}
        />
        {/* Trouble takes the place of the words, so no button moves under a thumb. */}
        <div className="min-h-24">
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
            <p className="line-clamp-3 text-xl leading-7">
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
        </div>
      </section>

      <Button
        className={`${big} min-h-28 text-2xl [&_svg:not([class*='size-'])]:size-7`}
        disabled={still}
        onClick={() =>
          status?.paused ? tap("Continue", "resume") : tap("Pause", "pause")
        }
      >
        {status?.paused ? <PlayIcon /> : <PauseIcon />}
        {status?.paused ? "Continue" : "Pause"}
      </Button>
      <p role="status" className="h-5 text-center text-sm">
        {tapped}
      </p>
      <div className="grid grid-cols-2 gap-3">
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
      <Button
        variant={off ? "default" : "destructive"}
        className={`${big} mt-auto`}
        disabled={!status?.script || !!trouble}
        onClick={() =>
          off
            ? tap("Turn on", "on")
            : setSure({
                title: "Turn the prompter off?",
                yes: () => tap("Turn off", "off"),
              })
        }
      >
        <PowerIcon />
        {off ? "Turn on" : "Turn off"}
      </Button>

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
