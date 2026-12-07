import { DoorNav } from '@/components/DoorNav'
import { GuidedRelease } from '@/pages/build/GuidedRelease'
import { Switchboard } from '@/pages/build/Switchboard'

/**
 * Door 2: Build a release. The switchboard shows what each published channel costs, from the
 * boundary checker and the committed channel audits; the guided release builds one for real.
 */
export function BuildRelease() {
  return (
    <main className="min-h-screen overflow-x-hidden bg-paper text-ink">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
        <DoorNav label="Doors" />
        <p className="mt-8 font-mono text-[10px] uppercase tracking-[0.16em] text-brass">
          Door 2 · Hands on
        </p>
        <h1 className="mt-2 font-display text-4xl leading-tight sm:text-5xl">Build a release</h1>
        <p className="mt-3 max-w-2xl font-sans text-base leading-relaxed text-muted">
          A private release is more than its synthetic table. It also says how many rows it has,
          what range each column spans, which seed made the noise, and how good it is. Epsilon
          covers the table. Flip the switches to see which of the rest gives people away.
        </p>
        <Switchboard />
        <GuidedRelease />
        <footer className="mt-16 border-t border-line pt-6">
          <DoorNav label="Doors (end of page)" />
        </footer>
      </div>
    </main>
  )
}
