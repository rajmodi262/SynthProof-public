import { useEffect, useState } from 'react'

import { api } from '@/lib/api'
import type { CertificateVerifyResult } from '@/types'

// Top-level numbers a reader might be tempted to "improve". Only fields the sheet actually
// carries as numbers are offered.
const EDITABLE: { key: string; label: string }[] = [
  { key: 'total_proved_eps', label: 'proved epsilon' },
  { key: 'num_rows', label: 'row count' },
  { key: 'total_audited_eps', label: 'audited epsilon' },
]

type Check = {
  state: 'idle' | 'checking' | 'done' | 'error'
  result?: CertificateVerifyResult
  error?: string
}

function Verdict({ check, label }: { check: Check; label: string }) {
  if (check.state === 'idle') return null
  if (check.state === 'checking') {
    return <p className="font-mono text-xs text-faint">checking the signature…</p>
  }
  if (check.state === 'error') {
    return (
      <p role="alert" className="rounded-lg border border-seal/50 bg-seal-bg p-3 text-xs text-seal">
        The verifier could not be reached: {check.error}
      </p>
    )
  }
  const r = check.result!
  const ok = r.signature_valid
  return (
    <div
      className={`rounded-xl border p-3 ${ok ? 'border-verify/50 bg-verify-bg' : 'border-seal/50 bg-seal-bg'}`}
      data-testid={`verdict-${label}`}
    >
      <p className={`font-sans text-sm font-semibold ${ok ? 'text-verify' : 'text-seal'}`}>
        {ok ? 'Signature verifies' : 'Signature does NOT verify'}
      </p>
      <p className="mt-1 font-sans text-xs leading-snug text-muted">
        {ok
          ? 'Every field is exactly what the key holder signed. That does not make the numbers true; it means nobody changed them after signing.'
          : 'The sheet was changed after it was signed, so nothing in it can be relied on.'}
      </p>
      {ok && r.key_source === 'embedded' && (
        <p className="mt-1 font-sans text-xs leading-snug text-muted">
          The key came from the sheet itself, so this proves the file is intact, not who signed it.
          Compare the key fingerprint with the publisher’s to know that.
        </p>
      )}
      <p className="mt-1 break-all font-mono text-[10px] text-faint">
        {r.key_fingerprint && `key fingerprint ${r.key_fingerprint}`}
        {r.error && ` ${r.error}`}
      </p>
    </div>
  )
}

/** Step 5: the signed sheet verifies; change one number and it does not. */
export function VerifyStep({ sheet }: { sheet: Record<string, unknown> }) {
  const [original, setOriginal] = useState<Check>({ state: 'idle' })
  const [edited, setEdited] = useState<Check>({ state: 'idle' })
  const fields = EDITABLE.filter((f) => typeof sheet[f.key] === 'number')
  const [field, setField] = useState(fields[0]?.key ?? '')
  const [value, setValue] = useState(fields[0] ? String(sheet[fields[0].key]) : '')
  // No key is passed: the verifier then reads the one embedded in the sheet and reports it as
  // "embedded", not "supplied". Passing the sheet's own key back would label it authenticated.

  async function verify(doc: Record<string, unknown>, set: (c: Check) => void) {
    set({ state: 'checking' })
    try {
      const result = await api.verifyCertificate(doc)
      set({ state: 'done', result })
    } catch (e) {
      set({ state: 'error', error: (e as Error).message || 'Verification failed.' })
    }
  }

  useEffect(() => {
    void verify(sheet, setOriginal)
  }, [sheet])

  const parsed = Number(value)
  const unchanged = field !== '' && parsed === sheet[field]
  const invalid = value.trim() === '' || !Number.isFinite(parsed)

  return (
    <div className="flex flex-col gap-4">
      <p className="font-sans text-sm leading-relaxed text-muted">
        The release’s Privacy Data Sheet is signed with an Ed25519 key. Anyone can check it, and any
        edit, even to one digit, breaks the signature.
      </p>
      <Verdict check={original} label="original" />

      {fields.length > 0 && (
        <form
          className="rounded-xl border border-line bg-card p-4"
          onSubmit={(e) => {
            e.preventDefault()
            if (invalid || unchanged) return
            void verify({ ...sheet, [field]: parsed }, setEdited)
          }}
        >
          <p className="font-sans text-sm font-semibold text-ink">Now change one number</p>
          <p className="mt-0.5 font-sans text-xs text-muted">
            Try making the release look more private than it is.
          </p>
          <div className="mt-3 flex flex-wrap items-end gap-2">
            <label className="flex min-w-0 flex-col gap-1 font-sans text-xs text-muted">
              Field
              <select
                className="field py-1.5!"
                value={field}
                onChange={(e) => {
                  setField(e.target.value)
                  setValue(String(sheet[e.target.value]))
                  setEdited({ state: 'idle' })
                }}
              >
                {fields.map((f) => (
                  <option key={f.key} value={f.key}>
                    {f.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="flex min-w-0 flex-1 flex-col gap-1 font-sans text-xs text-muted">
              New value
              <input
                className="field py-1.5! font-mono"
                inputMode="decimal"
                value={value}
                onChange={(e) => {
                  setValue(e.target.value)
                  setEdited({ state: 'idle' })
                }}
              />
            </label>
            <button
              type="submit"
              className="btn-seal"
              disabled={invalid || unchanged || edited.state === 'checking'}
            >
              Verify the edited sheet
            </button>
          </div>
          {unchanged && (
            <p className="mt-2 font-sans text-[11px] text-faint">
              Change the value first: it still matches what was signed.
            </p>
          )}
          <div className="mt-3">
            <Verdict check={edited} label="edited" />
          </div>
        </form>
      )}
    </div>
  )
}
