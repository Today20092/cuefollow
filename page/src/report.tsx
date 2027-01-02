import { useEffect, useState } from "react"

import { run } from "@/api"
import { Badge } from "@/components/ui/badge"
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card"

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
type Report = {
  script: string
  date: string
  seconds: number
  again: number
  lines: Line[]
}

const kinds = {
  skipped: "Skipped",
  changed: "Words changed",
  repeated: "Said more than once",
  not_reached: "Not reached from here",
}

const count = (n: number, one: string) => `${n} ${one}${n === 1 ? "" : "s"}`

/** 75 → "1:15" */
const into = (s: number) =>
  `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`

const when = (start: Moment, end: Moment) =>
  `${into(start.seconds)} to ${into(end.seconds)} in the take (clock ${start.clock} to ${end.clock})`

function answer({ again, lines }: Report) {
  const early = lines.some((l) => l.kind === "not_reached")
  if (again)
    return `${count(again, "line")} to record again${early ? ", and you stopped before the end" : ""}.`
  if (early) return "You stopped before the end. The lines you read are fine."
  return "Nothing to record again."
}

/** What to record again. Asks only while the prompter is off. */
export function LastTake({ on }: { on: boolean }) {
  const [report, setReport] = useState<Report>()

  useEffect(() => {
    if (on) return // The newest take is the one being read.
    // No take yet is refused: then there is no card.
    run<Report>("report").then(setReport, () => setReport(undefined))
  }, [on])

  if (!report) return null
  return (
    <Card>
      <CardHeader>
        <CardTitle>
          <h2>Last take</h2>
        </CardTitle>
        <CardDescription>
          {report.script}, {report.date}, {into(report.seconds)} long
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        <p className="text-lg font-medium" role="status">
          {answer(report)}
        </p>
        {report.lines.length > 0 && (
          <ul
            tabIndex={0}
            aria-label="Lines in the last take"
            className="flex max-h-96 flex-col gap-4 overflow-y-auto rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
          >
            {report.lines.map((line) => (
              <li key={line.sentence} className="flex flex-col gap-1 text-sm">
                <div className="flex flex-wrap gap-2">
                  <Badge variant={line.again ? "destructive" : "secondary"}>
                    {kinds[line.kind]}
                  </Badge>
                  {line.again && <Badge variant="outline">Record again</Badge>}
                </div>
                <p className="font-medium">{line.text}</p>
                {line.left !== undefined && (
                  <p>{count(line.left, "line")} not read.</p>
                )}
                {line.heard && <p>Heard: “{line.heard}”</p>}
                {line.start && line.end && (
                  <p className="text-muted-foreground tabular-nums">
                    {when(line.start, line.end)}
                  </p>
                )}
                {line.attempts && (
                  <ol className="list-inside list-decimal text-muted-foreground tabular-nums">
                    {line.attempts.map((a) => (
                      <li key={a.start.seconds}>
                        {when(a.start, a.end)}
                        {!a.complete && ", not finished"}
                        {a.keep && (
                          <strong className="text-foreground">
                            {" "}
                            Keep this one.
                          </strong>
                        )}
                      </li>
                    ))}
                  </ol>
                )}
              </li>
            ))}
          </ul>
        )}
      </CardContent>
    </Card>
  )
}
