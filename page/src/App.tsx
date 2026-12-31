import { PauseIcon, PlayIcon, PowerIcon } from "lucide-react"
import { useCallback, useEffect, useState } from "react"

import { Refused, run, type Status } from "@/api"
import { LookCard } from "@/look"
import { LastTake } from "@/report"
import { UsePhone } from "@/phone"
import { Scripts } from "@/scripts"
import { Shortcuts } from "@/shortcuts"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent } from "@/components/ui/card"
import { Progress } from "@/components/ui/progress"
import { Toaster, toast } from "@/components/ui/toast"

function elgatoText({ plugged_in, screen_ready }: Status["elgato"]) {
  if (screen_ready) return "Elgato ready"
  return plugged_in
    ? "Elgato plugged in, but not a screen"
    : "Elgato not plugged in"
}

export function App() {
  const [status, setStatus] = useState<Status>()
  const [stopped, setStopped] = useState("")

  const act = useCallback(
    async (command: string, given?: Record<string, unknown>) => {
      try {
        setStatus(await run(command, given))
        setStopped("")
      } catch (e) {
        if (e instanceof Refused && e.reason === "stopped")
          setStopped(e.message)
        else toast.error(e instanceof Error ? e.message : "That did not work.")
      }
    },
    []
  )

  useEffect(() => {
    let timer = 0
    const poll = async () => {
      if (!document.hidden) await act("status")
      timer = window.setTimeout(() => void poll(), 300)
    }
    void poll()
    return () => clearTimeout(timer)
  }, [act])

  if (!status)
    return (
      <main className="p-6">
        <h1 className="text-xl font-semibold">CueFollow</h1>
        <p role="status">{stopped || "Connecting…"}</p>
      </main>
    )

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 p-4 sm:p-6">
      <header className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-xl font-semibold">CueFollow</h1>
        <Badge
          variant={status.elgato.screen_ready ? "secondary" : "destructive"}
        >
          {elgatoText(status.elgato)}
        </Badge>
        <UsePhone />
      </header>

      {stopped && (
        <Alert variant="destructive">
          <AlertTitle>The prompter stopped</AlertTitle>
          <AlertDescription>{stopped}</AlertDescription>
        </Alert>
      )}
      {status.on && status.problem && status.problem !== "Loading…" && (
        <Alert variant="destructive">
          <AlertTitle>It cannot hear you</AlertTitle>
          <AlertDescription>{status.problem}</AlertDescription>
        </Alert>
      )}

      <Card>
        <CardContent className="flex flex-col gap-5">
          <div className="flex flex-wrap items-center gap-4">
            <Button
              size="lg"
              variant={status.on ? "outline" : "default"}
              disabled={!status.script}
              onClick={() => void act(status.on ? "off" : "on")}
            >
              <PowerIcon data-icon="inline-start" />
              {status.on ? "Turn off" : "Turn on"}
            </Button>
            <div className="min-w-0 flex-1">
              <p className="truncate font-medium">
                {status.script ?? "Choose a script below"}
              </p>
              <p className="truncate text-sm text-muted-foreground">
                {status.on
                  ? status.paused
                    ? "Paused"
                    : status.problem === "Loading…"
                      ? "Getting ready…"
                      : `Next: ${status.next_words || "the end"}`
                  : "Off. The microphone is off too."}
              </p>
            </div>
          </div>
          {status.on && (
            <>
              <div className="flex flex-col gap-2">
                <div className="flex justify-between gap-4 text-sm">
                  <span className="truncate">
                    {status.part
                      ? `${status.part.title} (part ${status.part.number} of ${status.part.of})`
                      : "Progress"}
                  </span>
                  <span className="tabular-nums">
                    {status.word} of {status.words} words
                    {status.left_words && ` · ${status.left_words}`}
                  </span>
                </div>
                <Progress
                  aria-label="Script read"
                  value={status.words ? (100 * status.word) / status.words : 0}
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  onClick={() => void act(status.paused ? "resume" : "pause")}
                >
                  {status.paused ? (
                    <PlayIcon data-icon="inline-start" />
                  ) : (
                    <PauseIcon data-icon="inline-start" />
                  )}
                  {status.paused ? "Continue" : "Pause"}
                </Button>
                {(
                  [
                    ["Back a paragraph", "paragraph", -1],
                    ["Restart part", "part", -1],
                    ["Next part", "part", 1],
                    ["Start over", "line", -10_000],
                  ] as const
                ).map(([label, unit, by]) => (
                  <Button
                    key={label}
                    variant="outline"
                    onClick={() => void act("move", { unit, by })}
                  >
                    {label}
                  </Button>
                ))}
                <Shortcuts list={status.shortcuts} />
              </div>
              <div className="flex items-center gap-3 text-sm">
                <span className="shrink-0">Mic level</span>
                <div className="flex-1">
                  <Progress
                    aria-label="Mic level"
                    value={100 * status.mic_level}
                  />
                </div>
              </div>
            </>
          )}
        </CardContent>
      </Card>

      <LastTake on={status.on} />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Scripts current={status.script} act={act} />
        <LookCard look={status.settings} act={act} />
      </div>
      <Toaster />
    </main>
  )
}
