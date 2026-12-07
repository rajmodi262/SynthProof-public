import { KpiCard } from './KpiCard'
import type { LedgerState, RunResult } from '@/types'
import { useTerms } from './terms/PlainEnglish'

interface KpiRowProps {
  result: RunResult | null
  ledger: LedgerState | null
  activeExplainer: string | null
  onOpenExplainer: (key: string) => void
}

export function KpiRow({
  result,
  ledger,
  activeExplainer,
  onOpenExplainer,
}: KpiRowProps) {
  const { t } = useTerms()
  const m = result?.measurements ?? null
  const audit = result?.audit ?? null
  const sheet = result?.sheet ?? null

  // ONE source per card, named in its `source` prop and shown on hover. The signed sheet is
  // preferred where it carries the value, because that is the artefact a third party checks.
  // There used to be fallbacks (`sheet.total_proved_eps ?? measurements.proved_eps`, and a
  // `sheet.rows` the server never sends), which made "where did this number come from" have
  // two answers. e2e/console.spec.ts resolves every `data-source` against the real run stream.
  const num = (v: unknown) => (typeof v === 'number' ? v : null)
  const provedEps = num(sheet?.total_proved_eps)
  const auditedEps = num(sheet?.total_audited_eps)
  const ceiling = audit?.ceiling ?? null
  const correlationError = m?.correlation_error ?? null
  const rows = num(sheet?.num_rows)
  const ledgerCount = ledger?.count ?? null
  const ledgerVerified = ledger?.verified ?? null

  // Honesty determination: Did proved eps fall within the audit reach?
  const auditInformative =
    typeof provedEps === 'number' && typeof ceiling === 'number'
      ? provedEps <= ceiling
      : null

  return (
    <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4 xl:grid-cols-7">
      {/* 1. Privacy spent */}
      <KpiCard
        id="privacy-spent"
        source="run.sheet.total_proved_eps"
        keyLabel={t('kpi.proved.key')}
        value={typeof provedEps === 'number' ? provedEps.toFixed(3) : null}
        unit="ε"
        laymanLabel={t('kpi.proved.lay')}
        isOpen={activeExplainer === 'epsilon'}
        onClick={() => onOpenExplainer('epsilon')}
      />

      {/* 2. Privacy audited */}
      <KpiCard
        id="privacy-audited"
        source="run.sheet.total_audited_eps"
        keyLabel={t('kpi.audited.key')}
        value={typeof auditedEps === 'number' ? auditedEps.toFixed(3) : null}
        unit="ε"
        laymanLabel={t('kpi.audited.lay')}
        isOpen={activeExplainer === 'ceiling' && activeExplainer !== null}
        onClick={() => onOpenExplainer('ceiling')}
      />

      {/* 3. Audit reach */}
      <KpiCard
        id="audit-reach"
        source="run.audit.ceiling"
        keyLabel={t('kpi.ceiling.key')}
        value={typeof ceiling === 'number' ? ceiling.toFixed(2) : null}
        unit="ε max"
        laymanLabel={t('kpi.ceiling.lay')}
        chip={
          auditInformative !== null
            ? {
                text: auditInformative ? t('kpi.ceiling.inRange') : t('kpi.ceiling.overReach'),
                variant: auditInformative ? 'verify' : 'seal',
              }
            : undefined
        }
        isOpen={activeExplainer === 'ceiling'}
        onClick={() => onOpenExplainer('ceiling')}
      />

      {/* 4. Faithfulness */}
      <KpiCard
        id="faithfulness"
        source="run.measurements.correlation_error"
        keyLabel={t('kpi.fidelity.key')}
        value={typeof correlationError === 'number' ? correlationError.toFixed(3) : null}
        unit="MAE"
        laymanLabel={t('kpi.fidelity.lay')}
        isOpen={activeExplainer === 'faithfulness'}
        onClick={() => onOpenExplainer('faithfulness')}
      />

      {/* 5. Records */}
      <KpiCard
        id="records"
        source="run.sheet.num_rows"
        keyLabel={t('kpi.size.key')}
        value={typeof rows === 'number' ? rows.toLocaleString() : null}
        unit="rows"
        laymanLabel={t('kpi.size.lay')}
        isOpen={activeExplainer === 'aim'}
        onClick={() => onOpenExplainer('aim')}
      />

      {/* 6. Ledger height */}
      <KpiCard
        id="ledger-height"
        source="ledger.count"
        keyLabel={t('kpi.ledger.key')}
        value={typeof ledgerCount === 'number' ? ledgerCount : null}
        unit="sealed"
        laymanLabel={t('kpi.ledger.lay')}
        isOpen={activeExplainer === 'ledger'}
        onClick={() => onOpenExplainer('ledger')}
      />

      {/* 7. Seal */}
      <KpiCard
        id="seal"
        source="ledger.verified"
        keyLabel={t('kpi.seal.key')}
        value={ledgerVerified === null ? null : ledgerVerified ? 'INTACT' : 'BROKEN'}
        laymanLabel={t('kpi.seal.lay')}
        chip={
          ledgerVerified !== null
            ? {
                text: ledgerVerified ? t('kpi.seal.verified') : t('kpi.seal.cracked'),
                variant: ledgerVerified ? 'verify' : 'seal',
              }
            : undefined
        }
        isOpen={activeExplainer === 'seal'}
        onClick={() => onOpenExplainer('seal')}
      />
    </div>
  )
}
