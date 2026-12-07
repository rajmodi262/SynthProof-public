export interface ChoiceOption<V extends string> {
  value: V
  label: string
}

/**
 * A segmented radio group: real radio inputs (visually hidden) inside a fieldset with a legend,
 * so arrow keys move between options and assistive tech announces the group and the choice.
 *
 * `value` may be null: nothing is chosen until the person picks. The upload wizard uses that for
 * a text-coded column, where any default would be a silent decision about the data.
 */
export function Choice<V extends string>({
  name,
  legend,
  hint,
  value,
  options,
  onChange,
  stack = false,
  describedBy,
  invalid = false,
}: {
  name: string
  legend: string
  hint?: string
  value: V | null
  options: readonly ChoiceOption<V>[]
  onChange: (v: V) => void
  /** One option per line on a phone, for long labels. */
  stack?: boolean
  describedBy?: string
  invalid?: boolean
}) {
  const cols =
    options.length === 2
      ? stack
        ? 'grid-cols-1 sm:grid-cols-2'
        : 'grid-cols-2'
      : 'grid-cols-1 sm:grid-cols-3'
  return (
    <fieldset className="min-w-0" aria-describedby={describedBy} aria-invalid={invalid || undefined}>
      <legend className="font-sans text-sm font-semibold text-ink">{legend}</legend>
      {hint && <p className="mt-0.5 font-sans text-xs leading-snug text-muted">{hint}</p>}
      <div
        className={`mt-2 grid gap-1 rounded-lg border bg-paper-2 p-1 ${cols} ${
          invalid ? 'border-seal/60' : 'border-line'
        }`}
      >
        {options.map((o) => {
          const checked = o.value === value
          return (
            <label
              key={o.value}
              className={`flex cursor-pointer items-center justify-center rounded-md px-2 py-1.5 text-center font-sans text-xs transition focus-within:outline-2 focus-within:outline-brass ${
                checked ? 'bg-card font-semibold text-ink shadow-e1' : 'text-muted hover:text-ink'
              }`}
            >
              <input
                type="radio"
                className="sr-only"
                name={name}
                value={o.value}
                checked={checked}
                onChange={() => onChange(o.value)}
              />
              {o.label}
            </label>
          )
        })}
      </div>
    </fieldset>
  )
}
