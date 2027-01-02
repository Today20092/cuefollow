import {
  AudioLinesIcon,
  ChevronsDownIcon,
  EarIcon,
  FilePenLineIcon,
  FlagIcon,
  GaugeIcon,
  HourglassIcon,
  LoaderCircleIcon,
  MicIcon,
  MicOffIcon,
  PauseIcon,
  PlayIcon,
  PowerIcon,
  RabbitIcon,
  RewindIcon,
  RotateCcwIcon,
  SkipBackIcon,
  SkipForwardIcon,
  TimerIcon,
  TurtleIcon,
  type LucideIcon,
} from "lucide-react"
import { useMemo, useState, type ReactNode } from "react"

import type { Act, Rule, Status } from "@/api"
import { into, type Report } from "@/report"
import { Screen } from "@/screen"
import { parse, spoken } from "@/script"
import { Shortcuts } from "@/shortcuts"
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
import { Button } from "@/components/ui/button"
import { Progress } from "@/components/ui/progress"

export type Voice =
  | "off"
  | "loading"
  | "deaf"
  | "paused"
  | "countdown"
  | "following"
  | "lost"
  | "moving"
  | "end"

const voices: Record<Voice, [string, string, LucideIcon]> = {
  off: ["Off. The microphone is off too.", "text-muted-foreground", PowerIcon],
  loading: ["Getting ready…", "text-muted-foreground", LoaderCircleIcon],
  deaf: ["It cannot hear you", "text-destructive", MicOffIcon],
  paused: [
    "Paused. Press Continue to follow your voice again.",
    "text-attention",
    PauseIcon,
  ],
  countdown: ["Get ready", "text-attention", HourglassIcon],
  following: ["Following your voice", "text-live", AudioLinesIcon],
  lost: ["Waiting for the next words of the script", "text-attention", EarIcon],
  moving: ["Moving at a steady speed", "text-live", ChevronsDownIcon],
  end: ["The end of the script", "text-muted-foreground", FlagIcon],
}
/** Without the voice, the same two say less. */
const steadily: Partial<Record<Voice, string>> = {
  off: "Off",
  paused: "Paused. Press Continue to go on.",
}

/** The take itself: what the prompter shows, whether it moves, and the ways back after a slip. */
export function Read({
  status,
  speed,
  text,
  voice,
  live,
  report,
  trouble,
  act,
  start,
  readFrom,
}: {
  status: Status
  /** The limits of steady scrolling. */
  speed?: Rule
  text?: string
  voice: Voice
  /** The program answers. */
  live: boolean
  report?: Report
  trouble: ReactNode
  act: Act
  start: () => Promise<boolean>
  readFrom: (script: string, line: string) => void
}) {
  const script = useMemo(() => parse(text ?? ""), [text])
  const words = useMemo(() => spoken(script), [script])
  const parts = script.filter((p) => p.kind === "heading")
  const [sure, setSure] = useState(false)

  // The program has no text in memory before the first start; then it begins at the top.
  const known = status.words > 0
  const same =
    !known ||
    (words.length === status.words &&
      words.slice(status.word, status.word + 8).join(" ") === status.next_words)
  const still = !live || !status.on
  const steady = status.speed !== null
  const [label, color, Icon] = voices[voice]
  const says =
    voice === "paused" && status.countdown
      ? "Paused. Continue starts the countdown again."
      : ((steady ? steadily[voice] : undefined) ?? label)
  const again =
    report?.script === status.script ? report.lines.filter((l) => l.again) : []

  if (!status.script)
    return (
      <p className="flex flex-col items-center gap-3 rounded-xl border bg-card p-10 text-center text-muted-foreground">
        <FilePenLineIcon aria-hidden="true" className="size-8" />
        No script chosen. Open one under Script and press Turn on.
      </p>
    )
  return (
    <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_17rem]">
      <section
        aria-label="Prompter"
        className="mx-auto flex w-full flex-col gap-3 lg:max-w-[max(34rem,calc((100dvh-var(--above))*1.7))]"
      >
        <div className="flex min-h-9 flex-wrap items-center gap-x-4 gap-y-1">
          <p className="flex items-center gap-2 text-base font-medium">
            <Icon
              aria-hidden="true"
              className={`size-5 shrink-0 ${live ? color : "text-muted-foreground"}`}
            />
            <span role="status">{live ? says : "Not connected"}</span>
          </p>
          {!steady && (
            <div className="flex min-w-32 flex-1 items-center gap-2 text-sm text-muted-foreground">
              <MicIcon aria-hidden="true" className="size-4 shrink-0" />
              <Progress
                aria-label="Mic level"
                className="flex-1 [&_[data-slot=progress-track]>*]:bg-live"
                value={still ? 0 : 100 * status.mic_level}
              />
            </div>
          )}
          <p className="ml-auto flex items-center gap-1.5 text-sm text-muted-foreground tabular-nums">
            <TimerIcon aria-hidden="true" className="size-4 shrink-0" />
            Session {into(status.seconds_read ?? 0)}
          </p>
        </div>

        <div className="@container relative">
          {same ? (
            <Screen
              script={script}
              at={status.word}
              look={status.settings}
              tabIndex={0}
              role="region"
              aria-label="What the prompter shows"
            />
          ) : (
            <p className="grid aspect-[1024/600] place-items-center rounded-lg bg-black p-6 text-center text-2xl text-white">
              {status.next_words || "The end"}
            </p>
          )}
          {/* As on the prompter: on the half that is not being read. */}
          {voice === "countdown" && (
            <p
              role="timer"
              aria-label="Seconds to go"
              className="absolute left-1/2 grid aspect-square h-1/3 -translate-1/2 place-items-center border-2 border-[#ffa94d] bg-black text-[14.6cqw] leading-none font-semibold text-white tabular-nums"
              style={{
                top: status.settings.reading_line > 50 ? "25%" : "75%",
              }}
            >
              {status.countdown}
            </p>
          )}
          {/* On the picture, so that no button moves during a take. */}
          {trouble && (
            <div className="absolute inset-x-2 bottom-2">{trouble}</div>
          )}
        </div>

        <div className="flex flex-col gap-1.5">
          <div className="flex justify-between gap-4 text-sm">
            <span className="truncate">
              {status.part
                ? `${status.part.title} (part ${status.part.number} of ${status.part.of})`
                : status.script}
            </span>
            <span className="shrink-0 text-muted-foreground tabular-nums">
              <span className={status.left_words && "max-sm:hidden"}>
                {status.word} of {status.words || words.length} words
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

        <div className="flex flex-wrap items-center gap-2">
          {status.on ? (
            <Button
              className="h-12 min-w-36 text-base"
              disabled={!live}
              onClick={() => void act(status.paused ? "resume" : "pause")}
            >
              {status.paused ? <PlayIcon /> : <PauseIcon />}
              {status.paused ? "Continue" : "Pause"}
            </Button>
          ) : (
            <Button
              className="h-12 min-w-36 text-base"
              disabled={!live}
              onClick={() => void start()}
            >
              <PowerIcon />
              Turn on
            </Button>
          )}
          {steady && (
            <div
              role="group"
              aria-label="Speed"
              className="flex flex-wrap items-center gap-2 sm:ml-2"
            >
              <Button
                className="h-10"
                variant="outline"
                disabled={!live || status.speed === speed?.min}
                onClick={() => void act("speed", { to: "slower" })}
              >
                <TurtleIcon data-icon="inline-start" />
                Slower
              </Button>
              <span
                role="status"
                className="min-w-20 text-center text-sm leading-tight tabular-nums"
              >
                <strong className="block text-lg leading-none">
                  {status.speed}
                </strong>{" "}
                words a minute
              </span>
              <Button
                className="h-10"
                variant="outline"
                disabled={!live || status.speed === speed?.max}
                onClick={() => void act("speed", { to: "faster" })}
              >
                <RabbitIcon data-icon="inline-start" />
                Faster
              </Button>
              {status.measured_speed !== null && (
                <Button
                  className="h-10"
                  variant="outline"
                  disabled={!live || status.speed === status.measured_speed}
                  onClick={() => void act("speed", { to: "measured" })}
                >
                  <GaugeIcon data-icon="inline-start" />
                  My own speed ({status.measured_speed})
                </Button>
              )}
            </div>
          )}
          {steady && <div className="w-full" />}
          {(
            [
              ["Back a paragraph", "paragraph", -1, RewindIcon],
              ["Restart part", "part", -1, SkipBackIcon],
              ["Next part", "part", 1, SkipForwardIcon],
            ] as const
          ).map(([label, unit, by, MoveIcon]) => (
            <Button
              key={label}
              className="h-10"
              variant="outline"
              disabled={still}
              onClick={() => void act("move", { unit, by })}
            >
              <MoveIcon data-icon="inline-start" />
              {label}
            </Button>
          ))}
          <AlertDialog open={sure} onOpenChange={setSure}>
            <AlertDialogTrigger
              render={
                <Button
                  className="h-10"
                  variant="outline"
                  disabled={!live || !status.word}
                />
              }
            >
              <RotateCcwIcon data-icon="inline-start" />
              Start over
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Start over from the top?</AlertDialogTitle>
                <AlertDialogDescription>
                  The prompter goes back to the first word.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Stay here</AlertDialogCancel>
                <AlertDialogAction
                  onClick={() => {
                    setSure(false)
                    void act("move", { unit: "line", by: -10_000 })
                  }}
                >
                  Start over
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
        {steady && status.measured_speed === null && (
          <p className="text-sm text-muted-foreground">
            To scroll at your own speed, first read for half a minute with
            Scrolling set to Your voice.
          </p>
        )}
      </section>

      <aside className="flex flex-col gap-6 rounded-xl border bg-card p-4">
        {parts.length > 0 && (
          <nav aria-labelledby="parts" className="flex flex-col gap-2">
            <h2 id="parts" className="font-medium">
              Go to a part
            </h2>
            <ol className="-mx-2 flex max-h-72 flex-col overflow-y-auto">
              {parts.map((p, i) => {
                const now = status.part?.number === i + 1
                return (
                  <li key={i}>
                    <Button
                      variant={now ? "secondary" : "ghost"}
                      className="h-auto w-full justify-start gap-2 px-2 py-2 text-left whitespace-normal focus-visible:ring-inset"
                      aria-current={now || undefined}
                      disabled={still}
                      onClick={() => void act("go", { target: String(i + 1) })}
                    >
                      <span className="w-5 shrink-0 text-right text-muted-foreground tabular-nums">
                        {i + 1}
                      </span>
                      {p.tokens.map((t) => t.text).join(" ")}
                    </Button>
                  </li>
                )
              })}
            </ol>
          </nav>
        )}
        {again.length > 0 && (
          <nav aria-labelledby="again" className="flex flex-col gap-2">
            <h2 id="again" className="font-medium">
              Lines to record again
            </h2>
            <ul className="-mx-2 flex max-h-72 flex-col overflow-y-auto">
              {again.map((l) => (
                <li key={l.sentence}>
                  <Button
                    variant="ghost"
                    className="h-auto w-full justify-start px-2 py-2 text-left whitespace-normal focus-visible:ring-inset"
                    disabled={!live}
                    onClick={() => readFrom(report!.script, l.text)}
                  >
                    <MicIcon data-icon="inline-start" className="self-start" />
                    <span className="line-clamp-2">{l.text}</span>
                  </Button>
                </li>
              ))}
            </ul>
          </nav>
        )}
        {!parts.length && !again.length && (
          <p className="text-sm text-muted-foreground">
            Start a line with ## in the script to get parts you can jump to.
          </p>
        )}
        {status.shortcuts.length > 0 && (
          <div className="-mx-2 border-t pt-3">
            <Shortcuts list={status.shortcuts} />
          </div>
        )}
      </aside>
    </div>
  )
}
