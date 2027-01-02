import { MicIcon } from "lucide-react"

import { run } from "@/api"
import { TakeWithMistake } from "@/pictures"
import { missed } from "@/script"
import { Button } from "@/components/ui/button"
import {
  Empty,
  EmptyDescription,
  EmptyHeader,
  EmptyTitle,
} from "@/components/ui/empty"
import {
  Select,
  SelectContent,
  SelectGroup,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select"

type Moment = { seconds: number; clock: string }
type Line = {
  sentence: number
  text: string
  kind: "skipped" | "changed" | "repeated" | "not_reached"
  again: boolean
  left?: number
  heard?: string
  start?: Moment
  end?: Moment
  attempts?: {
    start: Moment
    end: Moment
    complete: boolean
    keep: boolean
  }[]
}
export type Report = {
  take: string
  script: string
  date: string
  seconds: number
  fine: number
  again: number
  lines: Line[]
}
export type Take = {
  name: string
  script: string
  date: string
  seconds: number
}

/** The named take, or the newest one that followed the script. */
export const getReport = (take?: string) =>
  run<Report>("report", take ? { take } : {})

const kinds = {
  skipped: "Skipped",
  changed: "Words changed",
  repeated: "Said more than once",
  not_reached: "Not reached",
}

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`

/** 75 → "1:15" */
export const into = (s: number) =>
  `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`

/** Where it is in the recording; the clock helps when the camera started earlier. */
const Time = ({ start, end }: { start: Moment; end: Moment }) => (
  <span className="tabular-nums" title={`${start.clock} to ${end.clock}`}>
    {into(start.seconds)}–{into(end.seconds)}
    <span className="text-muted-foreground"> at {start.clock}</span>
  </span>
)

function answer({ again, lines }: Report) {
  const early = lines.some((l) => l.kind === "not_reached")
  if (again)
    return `${count(again, "line")} to record again${early ? ", and you stopped before the end" : ""}`
  if (early) return "You stopped before the end. The lines you read are fine."
  return "Nothing to record again"
}

/** The line, with the words that were not heard as written marked. */
function Text({ line }: { line: Line }) {
  if (line.kind !== "changed" || !line.heard) return line.text
  const gone = missed(line.text, line.heard)
  return line.text
    .split(/\s+/)
    .map((word, i) => (
      <span key={i}>
        {gone[i] ? (
          <mark className="rounded-sm bg-attention/20 px-0.5 text-foreground underline decoration-attention decoration-2 underline-offset-4">
            {word}
          </mark>
        ) : (
          word
        )}{" "}
      </span>
    ))
}

/** What to record again, and the way straight back to each line. */
export function LastTake({
  report,
  takes,
  steady,
  live,
  choose,
  readFrom,
}: {
  report?: Report
  takes: Take[]
  /** The text scrolls by itself, so new readings save no take. */
  steady: boolean
  live: boolean
  choose: (take: string) => void
  readFrom: (script: string, line: string) => void
}) {
  if (!report)
    return (
      <Empty className="border border-solid bg-card p-10">
        <TakeWithMistake />
        <EmptyHeader>
          <EmptyTitle>No take yet</EmptyTitle>
          <EmptyDescription>
            {steady
              ? "Steady scrolling does not listen, so it saves no take. To see the lines you skipped or changed here, set Scrolling to Your voice under Script."
              : "Read a script with the prompter on, then turn it off. The lines you skipped or changed show up here."}
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    )
  const name = (t: Take) => `${t.date} · ${t.script} · ${into(t.seconds)}`
  return (
    <section aria-labelledby="answer" className="flex flex-col gap-5">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <div role="status">
            <h2 id="answer" className="text-2xl font-semibold text-balance">
              {answer(report)}
            </h2>
          </div>
          <p className="text-muted-foreground">
            {report.script}, {report.date}, {into(report.seconds)} long.{" "}
            {count(report.fine, "line")} went well.
          </p>
          {steady && (
            <p className="text-muted-foreground">
              Steady scrolling is on, and it saves no new take.
            </p>
          )}
        </div>
        {takes.length > 1 && (
          <div className="flex w-full flex-col gap-1.5 sm:w-80 sm:max-w-full">
            <label htmlFor="take" className="text-sm font-medium">
              Take
            </label>
            <Select
              items={takes.map((t) => ({ value: t.name, label: name(t) }))}
              value={report.take}
              onValueChange={(take) => take && choose(take)}
            >
              <SelectTrigger id="take" className="w-full min-w-0">
                <SelectValue className="block min-w-0 truncate" />
              </SelectTrigger>
              <SelectContent>
                <SelectGroup>
                  {takes.map((t) => (
                    <SelectItem key={t.name} value={t.name}>
                      {name(t)}
                    </SelectItem>
                  ))}
                </SelectGroup>
              </SelectContent>
            </Select>
          </div>
        )}
      </div>

      {report.lines.length > 0 && (
        <ul className="divide-y rounded-xl border bg-card">
          {report.lines.map((line) => (
            <li
              key={line.sentence}
              className="grid gap-x-6 gap-y-2 p-4 md:grid-cols-[11rem_minmax(0,1fr)_auto]"
            >
              <div className="text-sm">
                <p
                  className={
                    line.again
                      ? "font-medium text-attention"
                      : "font-medium text-muted-foreground"
                  }
                >
                  {kinds[line.kind]}
                </p>
                {line.start && line.end && (
                  <Time start={line.start} end={line.end} />
                )}
              </div>
              <div className="flex max-w-[70ch] flex-col gap-1">
                <p className="text-base">
                  <Text line={line} />
                </p>
                {line.left !== undefined && (
                  <p className="text-sm text-muted-foreground">
                    {count(line.left, "line")} not read.
                  </p>
                )}
                {line.heard && (
                  <p className="text-sm text-muted-foreground">
                    Heard: “{line.heard}”
                  </p>
                )}
                {line.attempts && (
                  <ol className="list-inside list-decimal text-sm">
                    {line.attempts.map((a) => (
                      <li key={a.start.seconds}>
                        <Time start={a.start} end={a.end} />
                        {!a.complete && ", not finished"}
                        {a.keep && <strong> Keep this one.</strong>}
                      </li>
                    ))}
                  </ol>
                )}
              </div>
              {(line.again || line.kind === "not_reached") && (
                <Button
                  variant="outline"
                  className="h-10 justify-self-start"
                  disabled={!live}
                  aria-label={`${line.again ? "Record again" : "Continue here"}: ${line.text}`}
                  onClick={() => readFrom(report.script, line.text)}
                >
                  <MicIcon data-icon="inline-start" />
                  {line.again ? "Record again" : "Continue here"}
                </Button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
