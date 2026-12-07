/** Formatting for release-history values. Every value comes from the API; none is typed here. */

export function num(v: number | null | undefined, digits = 3): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—'
  return v.toFixed(digits)
}

export function small(v: number | null | undefined): string {
  if (v === null || v === undefined || !Number.isFinite(v)) return '—'
  return v.toExponential(0)
}

/** `2026-11-06T14:32:33.587012+00:00` as `2026-11-06 14:32:33 UTC`: stable in every locale. */
export function when(iso: string): string {
  return `${iso.slice(0, 19).replace('T', ' ')} UTC`
}
