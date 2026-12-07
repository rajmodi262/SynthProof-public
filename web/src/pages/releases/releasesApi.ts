/**
 * Release history (GET /api/releases, synthproof/api/routes/releases.py). Every call carries
 * this browser's session and the API key, if any (lib/api.ts `authHeaders`): the server keeps a
 * history per owner, and with no key the owner is this browser's session.
 */
import { authHeaders, errorText } from '@/lib/api'
import type { components } from '@/api/schema'

type Schemas = components['schemas']
export type ReleaseList = Schemas['ReleaseList']
export type ReleaseSummary = Schemas['ReleaseSummary']
export type ReleaseRecord = Schemas['ReleaseRecord']
export type ReleaseRef = Schemas['ReleaseRef']

export type DownloadKind = 'synthetic.csv' | 'sheet.json' | 'capsule.html'
export const DOWNLOAD_KINDS: DownloadKind[] = ['synthetic.csv', 'sheet.json', 'capsule.html']

const BASE = '/api/releases'

/** The filename the server names the file with: built from the id alone. */
export function downloadName(id: string, kind: DownloadKind): string {
  const [stem, ext] = kind.split('.')
  return `${id}_${stem}.${ext}`
}

/** A refused request, with its HTTP status (404: missing, malformed, or not yours). */
export class ReleaseApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

async function getJson<T>(path: string, fallback: string): Promise<T> {
  const res = await fetch(path, authHeaders())
  if (!res.ok) throw new ReleaseApiError(await errorText(res, fallback), res.status)
  return res.json() as Promise<T>
}

export const releasesApi = {
  list: () => getJson<ReleaseList>(BASE, 'The release history could not be read'),

  get: (id: string) =>
    getJson<ReleaseRecord>(`${BASE}/${encodeURIComponent(id)}`, 'The release could not be read'),

  /**
   * Fetches a stored artefact with this browser's headers (a plain link could not send them)
   * and saves it through a Blob link. The bytes are the server's, unchanged.
   */
  download: async (id: string, kind: DownloadKind): Promise<void> => {
    const res = await fetch(`${BASE}/${encodeURIComponent(id)}/${kind}`, authHeaders())
    if (!res.ok) throw new ReleaseApiError(await errorText(res, 'The download failed'), res.status)
    const url = URL.createObjectURL(await res.blob())
    try {
      const a = document.createElement('a')
      a.href = url
      a.download = downloadName(id, kind)
      a.rel = 'noopener'
      document.body.appendChild(a)
      a.click()
      a.remove()
    } finally {
      // Revoked after the click has been handled, so the save can read it.
      setTimeout(() => URL.revokeObjectURL(url), 1000)
    }
  },
}
