/* The upload wizard's schema draft. What could go wrong, and is pinned here:
 *
 *   a "declared" schema prefilled from the file: the preview's sample cells (or a min/max, or a
 *   category list) copied into the draft, which is Schema.infer_nonprivate signed as "declared"
 *   a text-coded column given a default reading, so "N" is converted without anyone choosing
 *   a wire shape the server does not read (domain / missing_codes emitted when default, a
 *   declared categorical with no list, bounds as strings)
 *   the cost request depending on values the person has not typed yet
 */
import { describe, expect, it } from 'vitest'

import type { UploadPreview } from '@/types'
import {
  ERR,
  chooseCode,
  columnErrors,
  costSchema,
  domainSourceOf,
  draftFromPreview,
  parseCategories,
  toSchema,
  toSchemaJson,
  validateDraft,
  type Draft,
} from './schemaDraft'

const PREVIEW: UploadPreview = {
  rows: 6,
  columns: [
    {
      name: 'age',
      suggested_kind: 'numerical',
      numeric_fraction: 1,
      text_codes: [],
      non_numeric_tokens: 0,
      sample: ['34', '51', '29', '77', '45'],
    },
    {
      name: 'income',
      suggested_kind: 'categorical',
      numeric_fraction: 0.8,
      text_codes: ['N'],
      non_numeric_tokens: 1,
      sample: ['1200', 'N', '3400', '98000', '51000'],
    },
    {
      name: 'region',
      suggested_kind: 'categorical',
      numeric_fraction: 0,
      text_codes: [],
      non_numeric_tokens: 4,
      sample: ['east', 'west', 'Atlantis', 'east', 'north'],
    },
  ],
}

function declared(): Draft {
  const d = draftFromPreview(PREVIEW)
  d[0] = { ...d[0], lower: '0', upper: '120' }
  d[1] = { ...chooseCode(d[1], 'missing'), lower: '0', upper: '200000' }
  d[2] = { ...d[2], categories: 'east, west\nnorth, south, east' }
  return d
}

describe('draftFromPreview', () => {
  it('leaves every bound and category list empty, whatever the preview shows', () => {
    const d = draftFromPreview(PREVIEW)
    for (const c of d) {
      expect(c.lower).toBe('')
      expect(c.upper).toBe('')
      expect(c.categories).toBe('')
      expect(c.domain).toBe('declared')
    }
    // No sample cell made it anywhere into the draft.
    const text = JSON.stringify(d)
    for (const v of ['34', '77', '98000', 'Atlantis', 'east']) expect(text).not.toContain(v)
  })

  it('takes the suggested kind, but reads a text-coded column as numerical with no choice made', () => {
    const [age, income, region] = draftFromPreview(PREVIEW)
    expect(age.kind).toBe('numerical')
    expect(region.kind).toBe('categorical')
    expect(income.kind).toBe('numerical')
    expect(income.textCodes).toEqual(['N'])
    expect(income.codeChoice).toBeNull()
  })
})

describe('validation', () => {
  it('blocks the columns step until each text code has a reading', () => {
    const d = draftFromPreview(PREVIEW)
    expect(columnErrors(d)).toEqual({ income: [ERR.code] })
    d[1] = chooseCode(d[1], 'categorical')
    expect(d[1].kind).toBe('categorical')
    expect(columnErrors(d)).toEqual({})
  })

  it('needs at least one released column', () => {
    const d = draftFromPreview(PREVIEW).map((c) => ({ ...c, include: false }))
    expect(columnErrors(d)['']).toEqual([ERR.none])
  })

  it('needs public bounds (lower below upper) and a category list for a declared domain', () => {
    const d = draftFromPreview(PREVIEW)
    d[1] = chooseCode(d[1], 'missing')
    const errs = validateDraft(d)
    expect(errs.age).toEqual([ERR.bounds])
    expect(errs.income).toEqual([ERR.bounds])
    expect(errs.region).toEqual([ERR.categories])

    d[0] = { ...d[0], lower: '120', upper: '0' }
    expect(validateDraft(d).age).toEqual([ERR.bounds])
    d[0] = { ...d[0], lower: 'abc', upper: '10' }
    expect(validateDraft(d).age).toEqual([ERR.bounds])
    expect(validateDraft(declared())).toEqual({})
  })

  it('asks a DP-estimated numeric column for its public outer range, and a DP category for nothing', () => {
    const d = draftFromPreview(PREVIEW)
    d[0] = { ...d[0], domain: 'dp-estimate' }
    d[1] = { ...chooseCode(d[1], 'missing'), lower: '0', upper: '1e7' }
    d[2] = { ...d[2], domain: 'dp-estimate' }
    const errs = validateDraft(d)
    expect(errs.age).toEqual([ERR.outer])
    expect(errs.region).toBeUndefined()
    expect(errs.income).toBeUndefined()
  })

  it('ignores a column that is not released', () => {
    const d = draftFromPreview(PREVIEW)
    d[0] = { ...d[0], include: false }
    d[1] = { ...d[1], include: false }
    d[2] = { ...d[2], categories: 'east' }
    expect(validateDraft(d)).toEqual({})
  })
})

describe('the wire shape', () => {
  it('matches synthproof/data/schema.py, with domain and missing_codes only when not default', () => {
    expect(toSchema(declared())).toEqual({
      columns: [
        { name: 'age', kind: 'numerical', lower: 0, upper: 120 },
        { name: 'income', kind: 'numerical', lower: 0, upper: 200000, missing_codes: ['N'] },
        { name: 'region', kind: 'categorical', categories: ['east', 'west', 'north', 'south'] },
      ],
    })
    expect(JSON.parse(toSchemaJson(declared()))).toEqual(toSchema(declared()))
  })

  it('sends a DP-estimated categorical with no list, and leaves out unreleased columns', () => {
    const d = declared()
    d[0] = { ...d[0], include: false }
    d[2] = { ...d[2], domain: 'dp-estimate' }
    expect(toSchema(d).columns).toEqual([
      { name: 'income', kind: 'numerical', lower: 0, upper: 200000, missing_codes: ['N'] },
      { name: 'region', kind: 'categorical', domain: 'dp-estimate' },
    ])
  })

  it('declares a text-coded column read as categorical without missing codes', () => {
    const d = declared()
    d[1] = { ...chooseCode(d[1], 'categorical'), categories: 'N, low, high' }
    expect(toSchema(d).columns[1]).toEqual({
      name: 'income',
      kind: 'categorical',
      categories: ['N', 'low', 'high'],
    })
  })

  it('splits categories on commas and new lines, trimmed and de-duplicated', () => {
    expect(parseCategories(' a, b\n\nc ,a,, ')).toEqual(['a', 'b', 'c'])
  })
})

describe('domainSourceOf mirrors release_domain_source', () => {
  it('inferred, declared, and any DP column', () => {
    const d = declared()
    expect(domainSourceOf(d, 'inferred')).toBe('inferred-nonprivate')
    expect(domainSourceOf(d, 'declare')).toBe('declared')
    d[2] = { ...d[2], domain: 'dp-estimate' }
    expect(domainSourceOf(d, 'declare')).toBe('dp-estimated')
    d[2] = { ...d[2], include: false }
    expect(domainSourceOf(d, 'declare')).toBe('declared')
  })
})

describe('a numerical column with text tokens too many to list (finding 2)', () => {
  const many: UploadPreview = {
    rows: 200,
    columns: [
      {
        name: 'score',
        suggested_kind: 'numerical',
        numeric_fraction: 0.94,
        text_codes: [],
        non_numeric_tokens: 12,
        sample: [],
      },
    ],
  }

  it('blocks the Columns step until its codes are typed, then sends them as missing_codes', () => {
    const [col] = draftFromPreview(many)
    expect(col.unlistedTokens).toBe(12)
    expect(columnErrors([col]).score).toEqual([ERR.typedCodes])
    const typed = { ...col, typedCodes: 'x, y\nx', lower: '0', upper: '100' }
    expect(columnErrors([typed])).toEqual({})
    expect(toSchema([typed]).columns[0]).toEqual({
      name: 'score',
      kind: 'numerical',
      lower: 0,
      upper: 100,
      missing_codes: ['x', 'y'],
    })
  })

  it('asks nothing once the column is categorical, and a listed text code is not double-counted', () => {
    const [col] = draftFromPreview(many)
    expect(columnErrors([{ ...col, kind: 'categorical' }])).toEqual({})
    // The coded income column lists its code, so it takes the code-choice path instead.
    expect(draftFromPreview(PREVIEW)[1].unlistedTokens).toBe(0)
  })
})

describe('costSchema', () => {
  it('is null when nothing is estimated', () => {
    expect(costSchema(declared())).toBeNull()
  })

  it('sends only the DP columns, with a placeholder outer range before one is typed', () => {
    const d = declared()
    d[0] = { ...d[0], domain: 'dp-estimate', lower: '', upper: '' }
    d[2] = { ...d[2], domain: 'dp-estimate' }
    expect(costSchema(d)).toEqual({
      columns: [
        { name: 'age', kind: 'numerical', lower: 0, upper: 1, domain: 'dp-estimate' },
        { name: 'region', kind: 'categorical', domain: 'dp-estimate' },
      ],
    })
  })
})
