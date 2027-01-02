import { SmartphoneIcon } from "lucide-react"
import { useEffect, useState } from "react"
import { renderSVG } from "uqr"

import { run } from "@/api"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"

type Phone = { on: boolean; problem: string | null; link: string | null }

export function UsePhone() {
  const [open, setOpen] = useState(false)
  const [phone, setPhone] = useState<Phone>()
  const [said, setSaid] = useState("")

  const ask = (turn: "on" | "off" | "show") =>
    run<{ phone: Phone }>("phone", { turn }).then(
      (answer) => setPhone(answer.phone),
      (e: Error) => setSaid(e.message)
    )

  // Opening turns the link on. The address can take a moment, so keep looking.
  const on = phone?.on
  useEffect(() => {
    if (!open || on === false) return
    const timer = window.setInterval(() => void ask("show"), 1000)
    return () => clearInterval(timer)
  }, [open, on])

  return (
    <Dialog
      open={open}
      onOpenChange={(next) => {
        setOpen(next)
        setSaid("")
        setPhone(undefined)
        if (next) void ask("on")
      }}
    >
      <DialogTrigger render={<Button variant="outline" />}>
        <SmartphoneIcon data-icon="inline-start" />
        <span className="max-sm:sr-only">Use your phone</span>
      </DialogTrigger>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Use your phone</DialogTitle>
          <DialogDescription>
            Your phone must be on your Tailscale network. Scan the code with its
            camera. Anyone with this link can control the prompter.
          </DialogDescription>
        </DialogHeader>
        {phone?.link ? (
          <>
            <img
              className="mx-auto size-56"
              alt="QR code of the phone link"
              src={`data:image/svg+xml,${encodeURIComponent(renderSVG(phone.link, { border: 4 }))}`}
            />
            <div className="flex gap-2">
              <Input
                readOnly
                aria-label="Phone link"
                value={phone.link}
                onFocus={(e) => e.target.select()}
              />
              <Button
                variant="outline"
                onClick={() =>
                  void navigator.clipboard.writeText(phone.link!).then(
                    () => setSaid("Copied."),
                    () => setSaid("Select the link and copy it.")
                  )
                }
              >
                Copy
              </Button>
            </div>
          </>
        ) : (
          <p>
            {phone && !phone.on
              ? "The phone link is off. Old links no longer work."
              : (phone?.problem ?? "Getting ready…")}
          </p>
        )}
        <p role="status" className="text-muted-foreground">
          {said}
        </p>
        {phone?.on === false ? (
          <Button onClick={() => void ask("on")}>Turn the link on</Button>
        ) : (
          <Button variant="destructive" onClick={() => void ask("off")}>
            Turn off the phone link
          </Button>
        )}
      </DialogContent>
    </Dialog>
  )
}
