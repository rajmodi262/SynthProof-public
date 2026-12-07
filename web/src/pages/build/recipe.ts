import type { Channel } from '@/types'

/**
 * A release "recipe": what goes into the artefact beside the synthetic table. Each switch maps
 * onto the Privacy Data Sheet fields the boundary checker reads (synthproof/audit/channels.py):
 *   rows        -> num_rows + release_rows_source   (C2, check RB2)
 *   bounds      -> domain_source                    (C3, check RB6): data -> inferred-nonprivate,
 *                  schema -> declared, dp -> dp-estimated
 *   seed        -> seed                             (C4, check RB1)
 *   trtr / corr / tstr -> evaluation.{trtr_f1, correlation_error, tstr_f1}  (C5-C8, check RB4)
 *   labelScores -> evaluation_privacy               (RB4: "leak" unlabelled, "outside" labelled)
 *
 * The sheet is a sketch, not a release: nothing is computed, so every value is a word ("exact
 * count", "published"), never an invented number. The checker reads only whether a field is
 * present and what basis it states, which is what the switches change.
 */
export interface Recipe {
  rows: 'exact' | 'declared'
  bounds: 'data' | 'schema' | 'dp'
  seed: 'published' | 'withheld'
  trtr: boolean
  corr: boolean
  tstr: boolean
  labelScores: boolean
}

/** Everything a naive release publishes, as the channel audits (W14, W14b) defined it. */
export const NAIVE: Recipe = {
  rows: 'exact',
  bounds: 'data',
  seed: 'published',
  trtr: true,
  corr: true,
  tstr: true,
  labelScores: false,
}

/**
 * What SynthProof's own release publishes (synthproof/api/routes/run.py `_signed_sheet`): a
 * declared row count, a declared schema (for datasets that have one), the seed withheld, and
 * all three scores, labelled outside epsilon. The guided release below builds exactly this.
 */
export const SYNTHPROOF_DEFAULTS: Recipe = {
  rows: 'declared',
  bounds: 'schema',
  seed: 'withheld',
  trtr: true,
  corr: true,
  tstr: true,
  labelScores: true,
}

/** The channel audits' "mitigated" form (W14): as the defaults, but only the holdout score. */
export const AUDITED_MITIGATED: Recipe = { ...SYNTHPROOF_DEFAULTS, trtr: false, corr: false }

export const PRESETS = [
  { id: 'naive', label: 'Naive release', recipe: NAIVE },
  { id: 'defaults', label: 'SynthProof defaults', recipe: SYNTHPROOF_DEFAULTS },
  { id: 'mitigated', label: 'Fewest channels', recipe: AUDITED_MITIGATED },
] as const

export function sameRecipe(a: Recipe, b: Recipe): boolean {
  return (Object.keys(a) as (keyof Recipe)[]).every((k) => a[k] === b[k])
}

export function anyScore(r: Recipe): boolean {
  return r.trtr || r.corr || r.tstr
}

/**
 * The sheet's word for each bounds choice. A sketch claiming `dp-estimated` carries no domain
 * charge in `mechanism_events` (nothing ran), so the checker answers "unverifiable" for it: RB6
 * accepts a DP-estimated domain only with the charge on record, which a real release carries.
 */
export const DOMAIN_SOURCE: Record<Recipe['bounds'], string> = {
  data: 'inferred-nonprivate',
  schema: 'declared',
  dp: 'dp-estimated',
}

/** The sheet this recipe would carry, in the shape /api/channels/report reads. */
export function buildSheet(r: Recipe): Record<string, unknown> {
  const sheet: Record<string, unknown> = {
    num_rows: r.rows === 'exact' ? 'exact count of the input' : 'declared before reading the data',
    domain_source: DOMAIN_SOURCE[r.bounds],
    seed: r.seed === 'published' ? 'published' : null,
  }
  if (r.rows === 'declared') sheet.release_rows_source = 'declared'
  const evaluation: Record<string, string> = {}
  if (r.trtr) evaluation.trtr_f1 = 'published'
  if (r.corr) evaluation.correlation_error = 'published'
  if (r.tstr) evaluation.tstr_f1 = 'published'
  if (Object.keys(evaluation).length > 0) {
    sheet.evaluation = evaluation
    if (r.labelScores) sheet.evaluation_privacy = 'measured on real data; outside epsilon'
  }
  return sheet
}

/** Channel kinds the recipe controls, for listing the ones it does not publish. */
export const SCORE_CHANNELS: { channel: string; name: string; key: 'trtr' | 'corr' | 'tstr' }[] = [
  { channel: 'C5', name: 'accuracy of a model trained on the real data', key: 'trtr' },
  { channel: 'C6', name: 'correlation error against the training data', key: 'corr' },
  { channel: 'C7', name: 'utility of the synthetic table on a real holdout', key: 'tstr' },
  { channel: 'C8', name: 'the same score, for a person in the holdout', key: 'tstr' },
]

/** Which audited form ("naive" or "mitigated") matches this recipe, per channel. */
export function activeForm(channel: string, r: Recipe): 'naive' | 'mitigated' | null {
  switch (channel) {
    case 'C2':
      return r.rows === 'exact' ? 'naive' : 'mitigated'
    case 'C3':
      // The channel audits measured bounds read from the data (naive) and a declared schema
      // (mitigated). A DP-estimated domain was not one of the audited forms, so no lane is marked.
      return r.bounds === 'data' ? 'naive' : r.bounds === 'schema' ? 'mitigated' : null
    case 'C4':
      return r.seed === 'published' ? 'naive' : 'mitigated'
    case 'C7':
    case 'C8':
      return r.labelScores ? 'mitigated' : 'naive'
    default:
      return 'naive'
  }
}

export const VERDICT_LABEL: Record<Channel['verdict'], string> = {
  leak: 'leak',
  unverifiable: 'unverifiable',
  outside: 'outside ε',
  inside: 'inside ε',
  withheld: 'withheld',
}

export const VERDICT_TONE: Record<Channel['verdict'], string> = {
  leak: 'text-seal',
  unverifiable: 'text-brass',
  outside: 'text-brass',
  inside: 'text-verify',
  withheld: 'text-faint',
}

/** The legend: what each verdict means, in one sentence. */
export const LEGEND: { verdict: Channel['verdict']; text: string }[] = [
  {
    verdict: 'leak',
    text: 'The file itself gives something away that epsilon does not cover.',
  },
  {
    verdict: 'unverifiable',
    text: 'Fine if the publisher is honest, but nothing in the file can prove it.',
  },
  {
    verdict: 'outside',
    text: 'Computed from real data; the file says so openly, so nobody is misled, but it is not private.',
  },
  { verdict: 'withheld', text: 'Not published, so there is nothing to leak.' },
  { verdict: 'inside', text: 'Covered by epsilon, or carries no information about anyone.' },
]

// One plain-English sentence per channel and verdict. Explanations of the rule, not results.
const REASONS: Record<string, Partial<Record<Channel['verdict'], string>>> = {
  C1: {
    unverifiable:
      'This sketch carries no accounting record, so the checker cannot recompute the table’s epsilon; a real release (below) carries one.',
    inside: 'The synthetic table is the thing epsilon was proved for.',
    leak: 'The table’s own accounting does not add up to the epsilon it claims.',
  },
  C2: {
    leak: 'An exact count tells anyone who knows everyone else whether one more person was in the data.',
    unverifiable:
      'A size fixed in advance reveals nothing, but nothing in the file can prove it was not read off the data.',
  },
  C3: {
    leak: 'Bounds read from the data move when an unusual person is added, so they can give that person away.',
    inside: 'Bounds from a declared schema are the same whoever is in the data.',
    unverifiable:
      'A domain estimated under DP is covered only when the sheet records its domain charge. This sketch carries no accounting record; a real release (below) carries one.',
  },
  C4: {
    leak: 'With the seed, anyone can replay the release for both versions of the data and see which one matches.',
    withheld: 'Without the seed, nobody outside can replay the noise.',
    unverifiable: 'The sheet does not say whether the seed is withheld.',
  },
  C5: {
    leak: 'This score comes from a model trained on the real data, with no noise, and the sheet does not say epsilon misses it.',
    outside:
      'The sheet honestly says epsilon does not cover this score, but it is still computed from the real data.',
  },
  C6: {
    leak: 'This number compares the synthetic table with the real training data, and the sheet does not say epsilon misses it.',
    outside:
      'The sheet honestly says epsilon does not cover this number, but it is still computed against the real data.',
  },
  C7: {
    leak: 'The score uses real holdout data and the sheet does not say epsilon misses it.',
    outside:
      'For someone in the training data this score only reads the private table through the synthetic one, and the sheet labels it outside epsilon.',
  },
  C8: {
    leak: 'The holdout is real people too, and epsilon does not cover them at all.',
    outside:
      'Labelled outside epsilon, which is honest: for a person in the holdout this score is not private at all.',
  },
}

const FALLBACK: Record<Channel['verdict'], string> = {
  leak: 'A boundary check found this channel published outside epsilon.',
  unverifiable: 'Nothing in the file can show this channel is safe.',
  outside: 'Published from real data and declared outside epsilon by the sheet itself.',
  inside: 'The checker found nothing here.',
  withheld: 'Not published.',
}

export function reasonFor(c: Pick<Channel, 'channel' | 'verdict'>): string {
  return REASONS[c.channel]?.[c.verdict] ?? FALLBACK[c.verdict]
}

/** The headline counts, over the channels around the table (C1 is shown on its own). */
export function headline(channels: Channel[]): { leaks: number; notCovered: number } {
  const around = channels.filter((c) => c.channel !== 'C1')
  return {
    leaks: around.filter((c) => c.verdict === 'leak').length,
    notCovered: around.filter((c) => c.verdict === 'unverifiable' || c.verdict === 'outside')
      .length,
  }
}

export function headlineText(h: { leaks: number; notCovered: number }): string {
  const leaks = `${h.leaks} leak${h.leaks === 1 ? '' : 's'}`
  return `${leaks} · ${h.notCovered} not covered`
}
