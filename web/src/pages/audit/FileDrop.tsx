/**
 * One file field of the audit form: a real, labelled <input type="file"> (so keyboard, screen
 * readers and Playwright's setInputFiles all work), which also accepts a file dragged onto it,
 * shows the chosen file's name and has a Remove button. The file is never read here.
 */
import { useId, useRef, useState, type DragEvent } from 'react'

interface FileDropProps {
  label: string
  hint: string
  accept: string
  file: File | null
  onChange: (file: File | null) => void
  disabled?: boolean
}

export function FileDrop({ label, hint, accept, file, onChange, disabled }: FileDropProps) {
  const id = useId()
  const input = useRef<HTMLInputElement>(null)
  const [over, setOver] = useState(false)

  const onDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    setOver(false)
    if (disabled) return
    const dropped = e.dataTransfer.files?.[0]
    if (dropped) onChange(dropped)
  }

  const remove = () => {
    if (input.current) input.current.value = ''
    onChange(null)
  }

  return (
    <div
      onDragOver={(e) => {
        e.preventDefault()
        if (!disabled) setOver(true)
      }}
      onDragLeave={() => setOver(false)}
      onDrop={onDrop}
      data-testid="file-drop"
      data-over={over}
      className={`flex min-w-0 flex-col gap-2 rounded-xl border-2 border-dashed p-4 transition-colors focus-within:border-brass ${
        over ? 'border-brass bg-paper-2' : 'border-line bg-card'
      }`}
    >
      <label htmlFor={id} className="font-sans text-sm font-semibold text-ink">
        {label}
      </label>
      <p id={`${id}-hint`} className="font-sans text-xs leading-relaxed text-muted">
        {hint}
      </p>
      <input
        ref={input}
        id={id}
        type="file"
        accept={accept}
        disabled={disabled}
        aria-describedby={`${id}-hint`}
        onChange={(e) => onChange(e.target.files?.[0] ?? null)}
        className="w-full min-w-0 font-sans text-xs text-muted file:mr-3 file:rounded-md file:border file:border-line file:bg-paper file:px-3 file:py-1.5 file:font-sans file:text-xs file:font-semibold file:text-ink hover:file:border-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
      />
      {file && (
        <p className="flex min-w-0 flex-wrap items-center gap-2 font-mono text-xs text-ink">
          <span className="min-w-0 break-all" data-testid="chosen-file">
            {file.name}
          </span>
          <button
            type="button"
            onClick={remove}
            disabled={disabled}
            aria-label={`Remove ${file.name}`}
            className="rounded-md border border-line px-2 py-0.5 font-sans text-xs text-ink hover:border-seal focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          >
            Remove
          </button>
        </p>
      )}
    </div>
  )
}
