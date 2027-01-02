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
    : "No Elgato Prompter found"
}

/** What to do when the text is not, or will not be, on the screen the owner chose. */
function screenHelp({ on, shown_on, elgato, settings }: Status) {
  const wantsElgato = ["Automatic", "Elgato Prompter"].includes(settings.screen)
  if (wantsElgato && elgato.plugged_in && !elgato.screen_ready)
    return {
      title: "Windows does not see the Elgato as a screen yet",
      text: "In Elgato Studio, select the Prompter and switch it to Display mode. In the older Camera Hub, set Prompter > Content > Type to Display.",
    }
  if (on && shown_on === "Window" && settings.screen !== "Window")
    return {
      title: "The text is in a window on your main screen",
      text: wantsElgato
        ? "Plug in the Elgato Prompter and the text moves there, or choose another screen. A Prompter XL is not recognized by itself yet: choose its 1920x1080 screen."
        : `${settings.screen} is not connected. Connect it, or choose another screen.`,
    }
}

/** Goes to a setting further down the page. */
const goTo = (id: string) => document.getElementById(id)?.focus()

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

  const help = stopped ? undefined : screenHelp(status)
  const deaf =
    !stopped && status.on && status.problem && status.problem !== "Loading…"

  const noMic = status.problem?.startsWith("No microphone")
  const loading = !stopped && status.on && status.problem === "Loading…"

  return (
    <main className="mx-auto flex max-w-6xl flex-col gap-6 p-4 sm:p-6">
      <header className="flex flex-wrap items-center gap-3">
        <h1 className="mr-auto text-xl font-semibold">CueFollow</h1>
        {!stopped && (
          <Badge variant={status.elgato.screen_ready ? "secondary" : "outline"}>
            {elgatoText(status.elgato)}
          </Badge>
        )}
        <UsePhone />
      </header>

      {stopped && (
        <Alert variant="destructive">
          <AlertTitle>The prompter stopped</AlertTitle>
          <AlertDescription>
            {stopped} This page connects again by itself.
          </AlertDescription>
        </Alert>
      )}

      <Card>
        <CardContent className="flex flex-col gap-5">
          <div className="flex flex-wrap items-center gap-4">
            <Button
              size="lg"
              variant={status.on ? "outline" : "default"}
              disabled={!status.script || !!stopped}
              onClick={() => void act(status.on ? "off" : "on")}
            >
              <PowerIcon data-icon="inline-start" />
              {status.on ? "Turn off" : "Turn on"}
            </Button>
            <div className="min-w-0 flex-1">
              <p className="truncate text-base font-medium">
                {status.script ?? "No script chosen"}
              </p>
              <p className="text-muted-foreground">
                {stopped
                  ? "Not connected"
                  : status.on
                    ? status.paused
                      ? "Paused. Press Continue to follow your voice again."
                      : status.problem === "Loading…"
                        ? "Getting ready…"
                        : `On: ${status.shown_on === "Window" ? "in a window" : status.shown_on}`
                    : status.script
                      ? "Off. The microphone is off too."
                      : "Open a script below and press Show on prompter."}
              </p>
            </div>
          </div>
          {status.on && !stopped && (
            <>
              <p className="line-clamp-2 min-h-14 text-xl leading-7 sm:min-h-7">
                <span className="text-muted-foreground">Next: </span>
                {status.next_words || "the end"}
              </p>
              <div className="flex flex-col gap-2">
                <div className="flex justify-between gap-4 text-sm">
                  <span className="truncate">
                    {status.part
                      ? `${status.part.title} (part ${status.part.number} of ${status.part.of})`
                      : "Progress"}
                  </span>
                  <span className="shrink-0 tabular-nums">
                    <span className={status.left_words && "max-sm:hidden"}>
                      {status.word} of {status.words} words
                      {status.left_words && " · "}
                    </span>
                    {status.left_words}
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
              {deaf && (
                <Alert variant="destructive">
                  <AlertTitle>It cannot hear you</AlertTitle>
                  <AlertDescription className="flex flex-col items-start gap-2">
                    {status.problem}
                    <Button
                      size="sm"
                      className="text-foreground"
                      variant="outline"
                      onClick={() => goTo(noMic ? "mic" : "speech-model")}
                    >
                      {noMic ? "Choose a microphone" : "Choose a speech model"}
                    </Button>
                  </AlertDescription>
                </Alert>
              )}
            </>
          )}
          {help && (
            <Alert>
              <AlertTitle>{help.title}</AlertTitle>
              <AlertDescription className="flex flex-col items-start gap-2">
                {help.text}
                <Button
                  size="sm"
                  className="text-foreground"
                  variant="outline"
                  onClick={() => goTo("screen")}
                >
                  Choose a screen
                </Button>
              </AlertDescription>
            </Alert>
          )}
        </CardContent>
      </Card>

      <LastTake on={status.on} />

      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_22rem]">
        <Scripts current={status.script} act={act} />
        <LookCard
          look={status.settings}
          voice={loading ? "Loading…" : deaf && !noMic ? "Not working" : ""}
          act={act}
        />
      </div>
      <Toaster />
    </main>
  )
}
