import { describe, expect, it } from 'vitest'

import { routeFromHash } from './Router'

describe('routeFromHash', () => {
  it('maps #/real-releases to its page', () => {
    expect(routeFromHash('#/real-releases')).toBe('real-releases')
  })

  it('maps the release history and its in-page views to one route', () => {
    expect(routeFromHash('#/releases')).toBe('releases')
    expect(routeFromHash('#/releases/rel_a')).toBe('releases')
    expect(routeFromHash('#/releases/compare/rel_a/rel_b')).toBe('releases')
    expect(routeFromHash('#/releasesX')).toBe('home')
  })

  it('still maps the doors, by their first segment', () => {
    expect(routeFromHash('#/build/upload')).toBe('build')
    expect(routeFromHash('#/alice')).toBe('alice')
    expect(routeFromHash('#/console')).toBe('console')
    expect(routeFromHash('#/audit')).toBe('audit')
    expect(routeFromHash('#/play')).toBe('play')
  })

  it('falls back to home for an unknown or empty route', () => {
    expect(routeFromHash('#/nope')).toBe('home')
    expect(routeFromHash('')).toBe('home')
    expect(routeFromHash('#/real-releasesX')).toBe('home')
  })
})
