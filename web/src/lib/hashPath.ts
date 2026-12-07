/**
 * In-page paths under a hash route. The router (src/Router.tsx) only looks at the first segment,
 * so a static host needs no rewrite rules; a page with views of its own parses the rest here.
 */

/** The segments after `#/`, without a query, each URI-decoded (an undecodable one is dropped). */
export function hashSegments(hash: string): string[] {
  const path = hash.replace(/^#\/?/, '').split('?')[0]
  const out: string[] = []
  for (const part of path.split('/')) {
    if (!part) continue
    try {
      out.push(decodeURIComponent(part))
    } catch {
      return out
    }
  }
  return out
}

export type ReleasesPath =
  | { view: 'list' }
  | { view: 'release'; id: string }
  | { view: 'compare'; a: string; b: string }

/**
 * `#/releases` (the list), `#/releases/<id>` (one release) and `#/releases/compare/<a>/<b>`.
 * Ids are passed through as written: the server validates them, and a bad one is its 404.
 */
export function releasesPath(hash: string): ReleasesPath {
  const [first, second, third, fourth] = hashSegments(hash)
  if (first !== 'releases' || !second) return { view: 'list' }
  if (second === 'compare') {
    return third && fourth ? { view: 'compare', a: third, b: fourth } : { view: 'list' }
  }
  return { view: 'release', id: second }
}

export const releaseHref = (id: string) => `#/releases/${encodeURIComponent(id)}`
export const compareHref = (a: string, b: string) =>
  `#/releases/compare/${encodeURIComponent(a)}/${encodeURIComponent(b)}`
