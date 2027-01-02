export type Look = {
  size: number
  width: number
  spacing: number
  reading_line: number
  font: string
  align: string
  notes: string
  mic: string
  speech_model: string
  screen: string
  time_left: string
  last_take: string
  shortcuts: string
  timer: string
  countdown: string
  scroll: string
  speed: number
}
export type Status = {
  on: boolean
  elgato: { plugged_in: boolean; screen_ready: boolean }
  shown_on: string | null
  script: string | null
  part: { number: number; of: number; title: string } | null
  word: number
  words: number
  next_words: string
  seconds_left: number | null
  left_words: string
  /** Seconds to go before the text moves. */
  countdown: number | null
  /** Since it was turned on, without the pauses. Nothing before the first word. */
  seconds_read: number | null
  /** Words a minute of steady scrolling. Nothing when it follows the voice. */
  speed: number | null
  measured_speed: number | null
  paused: boolean
  mic_level: number
  problem: string | null
  shortcuts: { keys: string; does: string; taken: boolean }[]
  settings: Look
}
export type Rule = {
  label: string
  now: number | string
  default: number | string
  min?: number
  max?: number
  unit?: string
  choices?: string[]
}
export type Rules = Record<keyof Look, Rule>
export type Act = (
  command: string,
  given?: Record<string, unknown>
) => Promise<boolean>
export type ScriptInfo = {
  name: string
  words: number
  changed: string
  on_prompter: boolean
  version: string
}
export type ScriptText = { name: string; version: string; text: string }

/** The prompter said no. `reason` is its stable code. */
export class Refused extends Error {
  reason: string
  constructor(reason: string, message: string) {
    super(message)
    this.reason = reason
  }
}

/** Run one command. The owner pressed the button, so it may interrupt a reading. */
export async function run<T = Status>(
  command: string,
  given: Record<string, unknown> = {}
): Promise<T> {
  const reply = await fetch("/api", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ command, force: true, ...given }),
  }).catch(() => {
    throw new Refused("stopped", "CueFollow is not running. Open it again.")
  })
  const answer = await reply.json()
  if (!answer.ok)
    throw new Refused(
      answer.reason ?? "failed",
      answer.message ?? "That did not work."
    )
  return answer
}
