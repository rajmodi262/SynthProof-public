/* Plain-English mode: one switch in the console header that swaps jargon for plain language
 * across the console. The wording lives in ./terms.ts; components read it through useTerms().
 *
 * Without a provider (every component test renders bare) the context is the expert default, so
 * a component never needs the provider to render its existing wording. */
import { createContext, useCallback, useContext, useMemo, useState, type ReactNode } from 'react'
import { PHRASES, TERMS, type PhraseKey, type TermKey } from './terms'

export const PLAIN_STORAGE_KEY = 'sp-plain-english'

interface PlainEnglishState {
  plain: boolean
  setPlain: (plain: boolean) => void
}

const PlainEnglishContext = createContext<PlainEnglishState>({
  plain: false,
  setPlain: () => undefined,
})

// Storage can be blocked (a private window, a sandboxed frame, site data disabled), and then
// even reading localStorage throws. The toggle must still work for the session.
function readStored(): boolean {
  try {
    return window.localStorage.getItem(PLAIN_STORAGE_KEY) === '1'
  } catch {
    return false
  }
}

function writeStored(plain: boolean) {
  try {
    window.localStorage.setItem(PLAIN_STORAGE_KEY, plain ? '1' : '0')
  } catch {
    // Not remembered across reloads; the switch still works for this page.
  }
}

export function PlainEnglishProvider({ children }: { children: ReactNode }) {
  const [plain, setPlainState] = useState(readStored)
  const setPlain = useCallback((next: boolean) => {
    setPlainState(next)
    writeStored(next)
  }, [])
  const value = useMemo(() => ({ plain, setPlain }), [plain, setPlain])
  return <PlainEnglishContext.Provider value={value}>{children}</PlainEnglishContext.Provider>
}

type PhraseArgs<K extends PhraseKey> = Parameters<(typeof PHRASES)[K]['expert']>

export function useTerms() {
  const { plain, setPlain } = useContext(PlainEnglishContext)
  return useMemo(() => {
    const mode = plain ? 'plain' : 'expert'
    /** A fixed label in the current vocabulary. */
    const t = (key: TermKey): string => TERMS[key][mode]
    /** A sentence that carries values, in the current vocabulary. */
    const phrase = <K extends PhraseKey>(key: K, ...args: PhraseArgs<K>): string =>
      (PHRASES[key][mode] as (...a: PhraseArgs<K>) => string)(...args)
    return { plain, setPlain, t, phrase }
  }, [plain, setPlain])
}

/** The header switch. A real toggle button, so assistive tech announces its state. */
export function PlainEnglishToggle() {
  const { plain, setPlain, t } = useTerms()
  return (
    <button
      type="button"
      aria-pressed={plain}
      onClick={() => setPlain(!plain)}
      title={t('header.plainToggleTitle')}
      className={`flex items-center gap-1.5 rounded-md border px-2 py-1 font-mono text-xs transition-colors ${
        plain
          ? 'border-brass bg-brass text-on-accent'
          : 'border-line text-muted hover:border-brass hover:text-ink'
      }`}
    >
      <span aria-hidden="true">Aa</span>
      <span className="hidden sm:inline">{t('header.plainToggle')}</span>
      <span className="sr-only sm:hidden">{t('header.plainToggle')}</span>
    </button>
  )
}
