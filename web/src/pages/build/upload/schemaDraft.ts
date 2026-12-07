import type { DomainSource, UploadPreview } from '@/types'

/**
 * The upload wizard's working copy of a public schema, and the one place it becomes the wire
 * shape `POST /api/upload` reads as `schema_json` (synthproof/data/schema.py):
 *
 *   {"columns": [{"name", "kind", "lower"?, "upper"?, "categories"?, "domain"?, "missing_codes"?}]}
 *
 * The rule this module exists to keep: a "declared" schema must hold facts the uploader states,
 * never values read off the file. So a draft starts with every bound and category list EMPTY,
 * even though the preview shows sample cells. Prefilling them from the data would be
 * `Schema.infer_nonprivate` signed as `declared`, the exact leak the checker's RB6 exists to
 * flag, with the flag removed.
 */

export type Kind = 'numerical' | 'categorical'
export type ColumnDomain = 'declared' | 'dp-estimate'
/** How a text-coded column is read: its codes mean "no value", or the column is categorical. */
export type CodeChoice = 'missing' | 'categorical'
/** Top-level choice: declare (or DP-estimate) per column, or let the server infer everything. */
export type DomainMode = 'declare' | 'inferred'

export interface ColumnDraft {
  name: string
  /** Left out of the release when false (the declared schema simply does not list it). */
  include: boolean
  kind: Kind
  domain: ColumnDomain
  /** Kept as typed, so a half-entered number is not rewritten under the cursor. */
  lower: string
  upper: string
  /** Comma- or newline-separated. */
  categories: string
  /** Text codes the preview found in this column ("N"). Empty for an ordinary column. */
  textCodes: string[]
  /** Required, with no default, whenever `textCodes` is non-empty. */
  codeChoice: CodeChoice | null
  /**
   * Distinct non-numeric values the preview counted but did not list (more than the server's
   * text-code limit), when `textCodes` is empty. A numerical declaration is refused until each
   * is a declared missing code, so the person types them in `typedCodes` or makes the column
   * categorical. 0 for a clean column.
   */
  unlistedTokens: number
  /** Missing codes the person typed for an `unlistedTokens` column; comma- or newline-separated. */
  typedCodes: string
  /** Share of the column's values that parse as numbers, as the preview reported it. */
  numericFraction: number
}

export type Draft = ColumnDraft[]

/** Kinds from the server's suggestion; bounds and categories deliberately left empty. */
export function draftFromPreview(preview: UploadPreview): Draft {
  return preview.columns.map((c) => ({
    name: c.name,
    include: true,
    kind: c.text_codes.length > 0 ? 'numerical' : c.suggested_kind,
    domain: 'declared',
    lower: '',
    upper: '',
    categories: '',
    textCodes: [...c.text_codes],
    codeChoice: null,
    unlistedTokens: c.text_codes.length > 0 ? 0 : (c.non_numeric_tokens ?? 0),
    typedCodes: '',
    numericFraction: c.numeric_fraction,
  }))
}

/** Applies the text-code choice: "missing" keeps the column numerical, the other makes it categorical. */
export function chooseCode(col: ColumnDraft, choice: CodeChoice): ColumnDraft {
  return { ...col, codeChoice: choice, kind: choice === 'missing' ? 'numerical' : 'categorical' }
}

export function parseCategories(text: string): string[] {
  const seen = new Set<string>()
  for (const raw of text.split(/[\n,]/)) {
    const v = raw.trim()
    if (v) seen.add(v)
  }
  return [...seen]
}

function parseNumber(text: string): number | null {
  if (text.trim() === '') return null
  const n = Number(text)
  return Number.isFinite(n) ? n : null
}

/** The bounds as numbers when both parse and lower < upper, else null. */
export function parsedBounds(col: ColumnDraft): [number, number] | null {
  const lo = parseNumber(col.lower)
  const hi = parseNumber(col.upper)
  return lo !== null && hi !== null && lo < hi ? [lo, hi] : null
}

export const ERR = {
  code: 'Choose what the text code means.',
  bounds: 'Enter public bounds, with the lower below the upper.',
  outer: 'Enter a public outer range, with the lower below the upper.',
  categories: 'List at least one public category, or choose DP-estimate.',
  none: 'Release at least one column.',
  typedCodes:
    'List the values that mean “no value” as missing codes, or make the column categorical.',
} as const

/** A numerical column holding text tokens the preview could not list: they must be typed. */
export function needsTypedCodes(c: ColumnDraft): boolean {
  return c.kind === 'numerical' && c.textCodes.length === 0 && c.unlistedTokens > 0
}

/**
 * Problems that block the Columns step: an unresolved text code, a numerical column whose
 * unlisted text tokens have not been typed as missing codes, or nothing released.
 */
export function columnErrors(draft: Draft): Record<string, string[]> {
  const out: Record<string, string[]> = {}
  for (const c of draft) {
    if (!c.include) continue
    if (c.textCodes.length > 0 && c.codeChoice === null) out[c.name] = [ERR.code]
    else if (needsTypedCodes(c) && parseCategories(c.typedCodes).length === 0) {
      out[c.name] = [ERR.typedCodes]
    }
  }
  if (!draft.some((c) => c.include)) out[''] = [ERR.none]
  return out
}

/**
 * Every problem in a declared draft, per column name ('' for the draft as a whole). An empty
 * object means `toSchemaJson` produces a schema the server accepts on these rules.
 */
export function validateDraft(draft: Draft): Record<string, string[]> {
  const out = columnErrors(draft)
  for (const c of draft) {
    if (!c.include) continue
    const errs = out[c.name] ?? []
    if (c.kind === 'numerical') {
      if (!parsedBounds(c)) errs.push(c.domain === 'dp-estimate' ? ERR.outer : ERR.bounds)
    } else if (c.domain === 'declared' && parseCategories(c.categories).length === 0) {
      errs.push(ERR.categories)
    }
    if (errs.length) out[c.name] = errs
  }
  return out
}

type WireColumn = {
  name: string
  kind: Kind
  lower?: number
  upper?: number
  categories?: string[]
  domain?: 'dp-estimate'
  missing_codes?: string[]
}

function wireColumn(c: ColumnDraft, bounds: [number, number] | null): WireColumn {
  const col: WireColumn = { name: c.name, kind: c.kind }
  if (c.kind === 'numerical') {
    if (bounds) {
      col.lower = bounds[0]
      col.upper = bounds[1]
    }
  } else if (c.domain === 'declared') {
    col.categories = parseCategories(c.categories)
  }
  // `domain` and `missing_codes` only when not the default, as Schema.to_dict emits them.
  if (c.domain === 'dp-estimate') col.domain = 'dp-estimate'
  if (c.kind === 'numerical' && c.codeChoice === 'missing' && c.textCodes.length > 0) {
    col.missing_codes = [...c.textCodes]
  } else if (needsTypedCodes(c) && parseCategories(c.typedCodes).length > 0) {
    col.missing_codes = parseCategories(c.typedCodes)
  }
  return col
}

/** The declared schema for the released columns, in the server's wire shape. */
export function toSchema(draft: Draft): { columns: WireColumn[] } {
  return { columns: draft.filter((c) => c.include).map((c) => wireColumn(c, parsedBounds(c))) }
}

export function toSchemaJson(draft: Draft): string {
  return JSON.stringify(toSchema(draft))
}

/** Mirrors synthproof.data.schema.release_domain_source. */
export function domainSourceOf(draft: Draft, mode: DomainMode): DomainSource {
  if (mode === 'inferred') return 'inferred-nonprivate'
  return draft.some((c) => c.include && c.domain === 'dp-estimate') ? 'dp-estimated' : 'declared'
}

/**
 * The schema `POST /api/domain/cost` is asked about while the draft is still being filled in:
 * only the DP-estimated columns. The cost is a function of how many columns of each kind are
 * estimated and nothing else (`DPDomainProfiler.query_count_for_schema` and
 * `thresholded_categoricals`; a declared column costs nothing, and the upload refuses a
 * declared categorical with no list). A DP numeric column whose outer range is not entered yet
 * is sent with a placeholder range, which the cost does not read; the backend test
 * `test_domain_cost_reads_only_the_dp_columns` pins that. Returns null when nothing is estimated.
 */
export function costSchema(draft: Draft): { columns: WireColumn[] } | null {
  const dp = draft.filter((c) => c.include && c.domain === 'dp-estimate')
  if (dp.length === 0) return null
  return {
    columns: dp.map((c) => {
      const col = wireColumn(c, parsedBounds(c) ?? [0, 1])
      delete col.missing_codes
      return col
    }),
  }
}
