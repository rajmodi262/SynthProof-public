/**
 * POST /api/audit/external (tracker E05, U03). Sends only the files the visitor chose, with the
 * console's usual auth header (lib/api.ts), and returns the channel-by-channel report. The server
 * reads every file in memory and keeps none of them; nothing here caches the files or the report.
 */
import { authHeaders, errorText } from '@/lib/api'
import type { ExternalAuditReport } from '@/types'

export interface AuditFiles {
  release: File
  sheet?: File | null
  source?: File | null
}

export async function auditRelease({ release, sheet, source }: AuditFiles): Promise<ExternalAuditReport> {
  const form = new FormData()
  form.append('release', release)
  if (sheet) form.append('sheet', sheet)
  if (source) form.append('source', source)
  const res = await fetch('/api/audit/external', authHeaders({ method: 'POST', body: form }))
  // The server's refusals are fixed sentences that never quote the files, so they are shown as-is.
  if (!res.ok) throw new Error(await errorText(res, 'The audit failed'))
  return res.json() as Promise<ExternalAuditReport>
}
