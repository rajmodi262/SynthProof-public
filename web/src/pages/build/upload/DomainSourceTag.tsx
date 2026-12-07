import { useTerms } from '@/components/terms/PlainEnglish'
import type { TermKey } from '@/components/terms/terms'

const TAG: Record<string, { term: TermKey; tone: string }> = {
  'inferred-nonprivate': { term: 'upload.tag.inferred', tone: 'border-seal/50 bg-seal-bg text-seal' },
  declared: { term: 'upload.tag.declared', tone: 'border-verify/40 bg-verify-bg text-verify' },
  'dp-estimated': { term: 'upload.tag.dp', tone: 'border-verify/40 bg-verify-bg text-verify' },
}

/**
 * Where a dataset's domain comes from, as the release will sign it. "inferred" is the one the
 * checker flags (RB6); the other two are labels of provenance, not a verdict: the checker's
 * verdict on a release comes from its signed sheet.
 */
export function DomainSourceTag({ source }: { source: string | null | undefined }) {
  const { t } = useTerms()
  if (!source) return null
  const tag = TAG[source]
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 font-mono text-[10px] ${
        tag ? tag.tone : 'border-line text-muted'
      }`}
      data-domain-source={source}
    >
      {tag ? t(tag.term) : source}
    </span>
  )
}
