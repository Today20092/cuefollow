import {
  BookOpenTextIcon,
  FilePenLineIcon,
  ListChecksIcon,
  PowerIcon,
  SettingsIcon,
} from "lucide-react"
import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type CSSProperties,
} from "react"

import {
  Refused,
  run,
  type Look,
  type Rules,
  type ScriptInfo,
  type ScriptText,
  type Status,
} from "@/api"
import { anyUnsaved, draft, save } from "@/drafts"
import { UsePhone } from "@/phone"
import { DisplayMode } from "@/pictures"
import { Read, type Voice } from "@/read"
import { getReport, LastTake, type Report, type Take } from "@/report"
import { Scripts } from "@/scripts"
import { Settings } from "@/settings"
import { Setup, type Step } from "@/setup"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Button } from "@/components/ui/button"
import { Toaster, toast } from "@/components/ui/toast"
import { ToggleGroup, ToggleGroupItem } from "@/components/ui/toggle-group"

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
      picture: true,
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

/** Goes to one of the lists under the title. */
const goTo = (id: string) => document.getElementById(id)?.focus()

/** What the prompter is doing. `still` is the time since the text last moved, in milliseconds. */
function voiceOf(
  { on, problem, paused, countdown, speed, word, words }: Status,
  still: number
): Voice {
  if (!on) return "off"
  // Steady scrolling needs no microphone and no model, so they cannot be in trouble.
  if (speed === null && problem)
    return problem === "Loading…" ? "loading" : "deaf"
  if (paused) return "paused"
  if (countdown) return "countdown"
  if (speed !== null) return word < words ? "moving" : "end"
  return still < 3000 ? "following" : "lost"
}

type View = "script" | "read" | "take" | "settings"
const views = [
  ["script", "Script", FilePenLineIcon],
  ["read", "Read", BookOpenTextIcon],
  ["take", "Last take", ListChecksIcon],
] as const

export function App() {
  const [status, setStatus] = useState<Status>()
  const [stopped, setStopped] = useState("")
  const [wanted, setView] = useState<View>("script")
  const [rules, setRules] = useState<Rules>()
  const [list, setList] = useState<ScriptInfo[]>()
  const [folder, setFolder] = useState("")
  const [chosen, setChosen] = useState<string>()
  const [text, setText] = useState<{ of: string; text: string }>()
  const [report, setReport] = useState<Report>()
  const [takes, setTakes] = useState<Take[]>([])
  const [still, setStill] = useState(Infinity)
  const wasOn = useRef(false)
  const moved = useRef({ word: -1, at: -Infinity })

  const act = useCallback(
    async (command: string, given?: Record<string, unknown>) => {
      try {
        const now = await run(command, given)
        if (now.word !== moved.current.word)
          moved.current = { word: now.word, at: performance.now() }
        setStill(performance.now() - moved.current.at)
        // The page follows the take: on shows the prompter, off shows what to record again.
        if (now.on && !wasOn.current) setView("read")
        wasOn.current = now.on
        setStatus(now)
        setStopped("")
        return true
      } catch (e) {
        if (e instanceof Refused && e.reason === "stopped")
          setStopped(e.message)
        else toast.error(e instanceof Error ? e.message : "That did not work.")
        return false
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

  useEffect(() => {
    const warn = (e: BeforeUnloadEvent) => {
      if (anyUnsaved()) e.preventDefault()
    }
    addEventListener("beforeunload", warn)
    return () => removeEventListener("beforeunload", warn)
  }, [])

  // These three fail only when the program has stopped, and the page already shows that.
  const refresh = useCallback(async () => {
    try {
      const answer = await run<{ folder: string; scripts: ScriptInfo[] }>(
        "scripts"
      )
      setList(answer.scripts)
      setFolder(answer.folder)
    } catch {
      // See above.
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
  const readRules = useCallback(() => {
    run<{ settings: Rules }>("settings").then(
      (answer) => setRules(answer.settings),
      () => {}
    )
  }, [])
  const live = !stopped
  useEffect(() => {
    if (live) readRules()
  }, [live, readRules])

  const open =
    list?.find((s) => s.name === chosen) ??
    list?.find((s) => s.name === status?.script) ??
    list?.[0]

  // Turned off in the settings or by a command: there is no such view.
  const keepsTakes = status?.settings.last_take === "on"
  const view = wanted === "take" && !keepsTakes ? "read" : wanted

  // The text that the prompter draws.
  const drawn = status?.script ?? undefined
  const version = list?.find((s) => s.name === drawn)?.version
  useEffect(() => {
    if (!drawn || !version) return
    let old = false
    run<ScriptText>("read", { name: drawn }).then(
      (file) => !old && setText({ of: drawn, text: file.text }),
      () => {}
    )
    return () => {
      old = true
    }
  }, [drawn, version])
  const shown = text?.of === drawn ? text?.text : undefined

  // Long takes answer late. Only the take that was asked for last is shown.
  const asked = useRef(0)
  const showReport = useCallback((take?: string) => {
    const mine = ++asked.current
    return getReport(take).then(
      (found) => {
        if (mine !== asked.current) return
        setReport(found)
        return found
      },
      (e: Error) => {
        if (mine === asked.current) throw e
      }
    )
  }, [])

  const on = status?.on
  const steady = !!status && status.speed !== null
  const loaded = useRef(false)
  const newest = useRef<string>(undefined)
  useEffect(() => {
    if (on === undefined || !keepsTakes) return
    const first = !loaded.current
    loaded.current = true
    if (on) return // The newest take is the one being read.
    run<{ takes: Take[] }>("takes").then(
      (answer) => setTakes(answer.takes),
      () => {}
    )
    // Refused without a take yet.
    showReport().then(
      (found) => {
        if (!found) return
        // Steady scrolling saves none, so the newest one is from before.
        if (!first && !steady && found.take !== newest.current) setView("take")
        newest.current = found.take
      },
      () => setReport(undefined)
    )
  }, [on, keepsTakes, steady, showReport])

  /** Turn on, but never with a text that is older than what the owner wrote. */
  const start = async (script?: string) => {
    const name = script ?? status?.script
    if (name && !(await save(name))) {
      setChosen(name)
      setView("script")
      toast.error(
        draft(name).conflict
          ? `“${name}” also changed somewhere else. Choose which text to keep, then turn on.`
          : "Not turned on, because your last words are not saved yet. Try again in a moment."
      )
      return false
    }
    return act("on", script ? { script } : {})
  }

  const readFrom = (script: string, line: string) => {
    void start(script).then((done) => {
      if (!done) return
      setView("read")
      void act("go", { target: line })
    })
  }

  if (!status)
    return (
      <main className="p-6">
        <h1 className="text-xl font-semibold">CueFollow</h1>
        <p role="status">{stopped || "Connecting…"}</p>
      </main>
    )

  const set = (values: Partial<Look>) => void act("set", { values })
  const help = live ? screenHelp(status) : undefined
  const voice = voiceOf(status, still)
  const deaf = live && voice === "deaf"
  // The height of all but the picture, so that Pause stays on screen under a warning.
  const above = (help || stopped ? 28.5 : 22.5) + (steady ? 3 : 0)
  const noMic = status.problem?.startsWith("No microphone")
  const bad: Step | undefined = deaf
    ? noMic
      ? "mic"
      : "speech_model"
    : undefined

  return (
    <main
      style={{ "--above": `${above}rem` } as CSSProperties}
      className="mx-auto flex max-w-[100rem] flex-col gap-4 p-4 lg:px-6"
    >
      <header className="flex flex-wrap items-center gap-x-6 gap-y-3">
        <h1 className="text-xl font-semibold">CueFollow</h1>
        <nav aria-label="Views" className="max-sm:order-last max-sm:w-full">
          <ToggleGroup
            aria-label="Views"
            spacing={0}
            variant="outline"
            className="bg-card max-sm:w-full"
            value={[view]}
            onValueChange={(next) => next[0] && setView(next[0] as View)}
          >
            {views
              .filter(([name]) => name !== "take" || keepsTakes)
              .map(([name, label, Icon]) => (
                <ToggleGroupItem
                  key={name}
                  value={name}
                  className="h-10 px-4! aria-pressed:bg-primary aria-pressed:text-primary-foreground max-sm:flex-1"
                >
                  <Icon data-icon="inline-start" className="max-md:hidden" />
                  {label}
                  {name === "take" && !!report?.again && (
                    <span
                      className="tabular-nums"
                      aria-label={`${report.again} to record again`}
                    >
                      ({report.again})
                    </span>
                  )}
                </ToggleGroupItem>
              ))}
          </ToggleGroup>
        </nav>
        <div className="ml-auto flex flex-wrap items-center justify-end gap-2">
          {status.on && (
            <Button
              variant="destructive"
              disabled={!live}
              onClick={() => void act("off")}
            >
              <PowerIcon data-icon="inline-start" />
              Turn off
            </Button>
          )}
          <UsePhone />
          <Button
            variant={view === "settings" ? "secondary" : "outline"}
            aria-current={view === "settings" ? "page" : undefined}
            onClick={() => setView("settings")}
          >
            <SettingsIcon data-icon="inline-start" />
            <span className="max-sm:sr-only">Settings</span>
          </Button>
        </div>
      </header>

      {stopped && (
        <Alert variant="destructive">
          <AlertTitle>The prompter stopped</AlertTitle>
          <AlertDescription>
            {stopped} This page connects again by itself.
          </AlertDescription>
        </Alert>
      )}

      {rules && view !== "take" && (
        <Setup
          look={status.settings}
          rules={rules}
          refresh={readRules}
          set={set}
          bad={bad}
          help={view === "settings"}
          says={{
            mic: deaf && noMic ? "Not connected" : "",
            speech_model:
              live && voice === "loading"
                ? "Loading…"
                : deaf && !noMic
                  ? "Not working"
                  : "",
            screen: live ? elgatoText(status.elgato) : "",
          }}
        />
      )}

      {help && view !== "take" && (
        <Alert>
          <AlertTitle>{help.title}</AlertTitle>
          <AlertDescription className="flex flex-wrap items-center gap-2">
            {help.picture && view !== "read" && <DisplayMode />}
            <span className="flex-1 basis-64">{help.text}</span>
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

      {/* Stays in the page, so that words that could not be saved yet are not lost. */}
      <div hidden={view !== "script"}>
        <Scripts
          list={list}
          folder={folder}
          open={open}
          on={status.on}
          live={live}
          refresh={refresh}
          choose={setChosen}
          start={start}
          look={status.settings}
          rules={rules}
          set={set}
        />
      </div>
      {view === "read" && (
        <Read
          status={status}
          speed={rules?.speed}
          text={shown}
          voice={voice}
          live={live}
          report={keepsTakes ? report : undefined}
          act={act}
          start={start}
          readFrom={readFrom}
          trouble={
            deaf && (
              <Alert variant="destructive">
                <AlertTitle>It cannot hear you</AlertTitle>
                <AlertDescription className="flex flex-wrap items-center justify-between gap-2">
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
            )
          }
        />
      )}
      {view === "settings" && rules && (
        <Settings look={status.settings} rules={rules} live={live} set={set} />
      )}
      {view === "take" && (
        <LastTake
          report={report}
          takes={takes}
          steady={steady}
          live={live}
          readFrom={readFrom}
          choose={(take) =>
            void showReport(take).catch((e: Error) => toast.error(e.message))
          }
        />
      )}
      <Toaster />
    </main>
  )
}
