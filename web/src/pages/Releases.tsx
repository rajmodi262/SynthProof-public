/**
 * Release history (tracker E04, U02): the releases this browser (or this key) completed, kept by
 * the server for their owner only (synthproof/api/releases.py). Three views under one hash route:
 *
 *   #/releases                     the list, newest first; pick two to compare
 *   #/releases/<id>                one release reopened: ChannelsPanel, figures, rows, downloads
 *   #/releases/compare/<a>/<b>     two side by side, compared here in the browser
 *
 * Every figure is the stored release's own (its signed sheet and its ledger charge); nothing is
 * recomputed and a download charges nothing.
 */
import { useEffect, useState } from 'react'

import { DoorNav } from '@/components/DoorNav'
import {
  PlainEnglishProvider,
  PlainEnglishToggle,
  useTerms,
} from '@/components/terms/PlainEnglish'
import { releasesPath, type ReleasesPath } from '@/lib/hashPath'
import { ReleaseCompare } from '@/pages/releases/ReleaseCompare'
import { ReleaseList } from '@/pages/releases/ReleaseList'
import {
  ReleaseApiError,
  releasesApi,
  type ReleaseList as List,
  type ReleaseRecord,
} from '@/pages/releases/releasesApi'
import { ReleaseView } from '@/pages/releases/ReleaseView'

type Load =
  | { state: 'loading' }
  | { state: 'failed'; notFound: boolean }
  | { state: 'list'; list: List }
  | { state: 'release'; record: ReleaseRecord }
  | { state: 'compare'; a: ReleaseRecord; b: ReleaseRecord }

function useReleasesPath(): ReleasesPath {
  const [path, setPath] = useState(() => releasesPath(window.location.hash))
  useEffect(() => {
    const onChange = () => setPath(releasesPath(window.location.hash))
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return path
}

const is404 = (err: unknown) => err instanceof ReleaseApiError && err.status === 404

function load(path: ReleasesPath): Promise<Load> {
  if (path.view === 'list') return releasesApi.list().then((list) => ({ state: 'list', list }))
  if (path.view === 'release') {
    return releasesApi.get(path.id).then((record) => ({ state: 'release', record }))
  }
  return Promise.all([releasesApi.get(path.a), releasesApi.get(path.b)]).then(([a, b]) => ({
    state: 'compare',
    a,
    b,
  }))
}

function Body() {
  const { t } = useTerms()
  const path = useReleasesPath()
  const key = JSON.stringify(path)
  const [view, setView] = useState<{ key: string; load: Load }>({ key, load: { state: 'loading' } })

  useEffect(() => {
    let live = true
    setView({ key, load: { state: 'loading' } })
    load(JSON.parse(key) as ReleasesPath)
      .then((l) => live && setView({ key, load: l }))
      .catch((err) => live && setView({ key, load: { state: 'failed', notFound: is404(err) } }))
    return () => {
      live = false
    }
  }, [key])

  // A view loaded for an earlier path is never shown for this one.
  const l: Load = view.key === key ? view.load : { state: 'loading' }

  // Focus the view's heading when it arrives, so a screen reader reads the new view next.
  useEffect(() => {
    if (l.state === 'loading') return
    document.querySelector<HTMLElement>('[data-view-heading]')?.focus()
  }, [l])

  const failedText =
    l.state === 'failed'
      ? path.view === 'compare'
        ? t('releases.compareNeedsTwo')
        : l.notFound
          ? t('releases.notFound')
          : t('releases.loadFailed')
      : ''

  return (
    <main className="min-h-screen overflow-x-hidden bg-paper text-ink">
      <div className="mx-auto max-w-6xl px-4 py-8 sm:px-6 sm:py-12">
        <DoorNav label="Doors" />
        <div className="mt-8 flex items-center justify-between gap-3">
          <p className="font-mono text-[10px] uppercase tracking-[0.16em] text-muted">
            {t('releases.eyebrow')}
          </p>
          <PlainEnglishToggle />
        </div>
        <h1 className="mt-2 font-display text-4xl leading-tight sm:text-5xl">{t('releases.title')}</h1>
        <p className="mt-3 max-w-3xl font-sans text-base leading-relaxed text-muted">
          {t('releases.intro')}
        </p>

        {l.state === 'loading' && (
          <p role="status" className="mt-8 font-mono text-xs text-faint">
            {t('releases.loading')}
          </p>
        )}
        {l.state === 'failed' && (
          <div className="mt-8">
            {path.view !== 'list' && (
              <a href="#/releases" className="font-mono text-xs text-faint hover:text-brass">
                {t('releases.back')}
              </a>
            )}
            <h2 tabIndex={-1} data-view-heading className="sr-only">
              {failedText}
            </h2>
            <p
              role="alert"
              className="mt-2 rounded-xl border border-line bg-card p-4 font-sans text-sm text-ink"
            >
              {failedText}
            </p>
          </div>
        )}
        {l.state === 'list' && <ReleaseList list={l.list} />}
        {l.state === 'release' && <ReleaseView record={l.record} />}
        {l.state === 'compare' && <ReleaseCompare a={l.a} b={l.b} />}

        <footer className="mt-16 border-t border-line pt-6">
          <DoorNav label="Doors (end of page)" />
        </footer>
      </div>
    </main>
  )
}

export function Releases() {
  return (
    <PlainEnglishProvider>
      <Body />
    </PlainEnglishProvider>
  )
}
