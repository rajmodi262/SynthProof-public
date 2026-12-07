import type { components } from '@/api/schema'

/** `POST /api/channels/report`: the checker's verdict per channel, with the audited evidence. */
export type ChannelsReport = components['schemas']['ChannelReportResponse']

// Kept here rather than in src/lib/api.ts so this door's change does not collide with the other
// doors being built in parallel. The key handling mirrors api.ts: an optional build-time key, sent
// as X-API-Key (the channels route is open today; sending it does no harm if that changes).
const API_KEY = (import.meta.env?.VITE_SYNTHPROOF_API_KEY ?? '') as string

export async function channelsReport(
  sheet: Record<string, unknown>,
  signal?: AbortSignal,
): Promise<ChannelsReport> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  if (API_KEY) headers['X-API-Key'] = API_KEY
  const res = await fetch('/api/channels/report', {
    method: 'POST',
    headers,
    body: JSON.stringify({ sheet }),
    signal,
  })
  if (!res.ok) {
    const detail = await res.text().catch(() => '')
    throw new Error(detail ? `${res.status}: ${detail}` : `Request failed (${res.status})`)
  }
  return res.json() as Promise<ChannelsReport>
}
