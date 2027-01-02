import { KeyboardIcon } from "lucide-react"

import type { Status } from "@/api"
import { Button } from "@/components/ui/button"
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog"

/** The keys that work in other programs, and which of them another program has. */
export function Shortcuts({ list }: { list: Status["shortcuts"] }) {
  const taken = list.filter((s) => s.taken)
  return (
    <>
      <Dialog>
        <DialogTrigger
          render={<Button variant="ghost" className="h-10 px-2" />}
        >
          <KeyboardIcon data-icon="inline-start" />
          Shortcuts
        </DialogTrigger>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Keyboard shortcuts</DialogTitle>
            <DialogDescription>
              These work in any program while the prompter is on.
            </DialogDescription>
          </DialogHeader>
          <dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-2">
            {list.map((s) => (
              <div key={s.keys} className="contents">
                <dt className="font-medium">{s.keys}</dt>
                <dd>
                  {s.does}
                  {s.taken && (
                    <span className="block text-destructive">
                      Used by another program
                    </span>
                  )}
                </dd>
              </div>
            ))}
          </dl>
        </DialogContent>
      </Dialog>
      {taken.length > 0 && (
        <p role="status" className="w-full px-2 text-sm text-destructive">
          Another program already uses {taken.map((s) => s.keys).join(", ")}.
          Those keys do not work here.
        </p>
      )}
    </>
  )
}
