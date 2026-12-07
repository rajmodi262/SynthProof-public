/** The doors' shared header and footer nav: back to the landing page, and across to the others. */
export function DoorNav({ label }: { label: string }) {
  return (
    <nav
      aria-label={label}
      className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 font-mono text-xs"
    >
      <a href="#/" className="text-faint hover:text-brass">
        ← all doors
      </a>
      <span className="flex gap-4">
        <a href="#/alice" className="text-faint hover:text-seal">
          Catch Alice
        </a>
        <a href="#/console" className="text-faint hover:text-verify">
          Expert console
        </a>
      </span>
    </nav>
  )
}
