import { lazy, Suspense, useEffect, useState } from 'react'

import { Landing } from '@/pages/Landing'

// The four doors (see src/pages/Landing.tsx). Hash routes, so the FastAPI service serves one
// index.html for all of them and a static host needs no rewrite rules.
const App = lazy(() => import('@/App'))
const CatchAlice = lazy(() => import('@/pages/CatchAlice').then((m) => ({ default: m.CatchAlice })))
const BuildRelease = lazy(() =>
  import('@/pages/BuildRelease').then((m) => ({ default: m.BuildRelease })),
)
const AuditRelease = lazy(() =>
  import('@/pages/AuditRelease').then((m) => ({ default: m.AuditRelease })),
)
// Evidence, not a door: the W14e audit of releases made by others (linked from Landing and the
// Catch Alice finale).
const RealReleasesPage = lazy(() =>
  import('@/pages/RealReleasesPage').then((m) => ({ default: m.RealReleasesPage })),
)

// Release history (F2): one route; its list, release and compare views are parsed in the page.
const Releases = lazy(() => import('@/pages/Releases').then((m) => ({ default: m.Releases })))

// The project explained as a game (linked from Landing); its real numbers are generated from results/.
const AuditGame = lazy(() => import('@/pages/AuditGame').then((m) => ({ default: m.AuditGame })))

const ROUTES = ['alice', 'build', 'console', 'audit', 'real-releases', 'releases', 'play'] as const

export type Route = 'home' | (typeof ROUTES)[number]

export function routeFromHash(hash: string): Route {
  const path = hash.replace(/^#\/?/, '').split(/[?/]/)[0]
  return (ROUTES as readonly string[]).includes(path) ? (path as Route) : 'home'
}

export function useHashRoute(): Route {
  const [route, setRoute] = useState<Route>(() => routeFromHash(window.location.hash))
  useEffect(() => {
    const onChange = () => {
      setRoute(routeFromHash(window.location.hash))
      window.scrollTo(0, 0)
    }
    window.addEventListener('hashchange', onChange)
    return () => window.removeEventListener('hashchange', onChange)
  }, [])
  return route
}

function Loading() {
  return (
    <div className="flex min-h-screen items-center justify-center bg-paper font-mono text-xs text-faint">
      loading…
    </div>
  )
}

export function Router() {
  const route = useHashRoute()
  return (
    <Suspense fallback={<Loading />}>
      {route === 'home' && <Landing />}
      {route === 'alice' && <CatchAlice />}
      {route === 'build' && <BuildRelease />}
      {route === 'console' && <App />}
      {route === 'audit' && <AuditRelease />}
      {route === 'real-releases' && <RealReleasesPage />}
      {route === 'releases' && <Releases />}
      {route === 'play' && <AuditGame />}
    </Suspense>
  )
}
