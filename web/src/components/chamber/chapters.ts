import type { ChapterInfo } from './types'

/** The five-step presentation walkthrough of the chamber ("Story Deck"). */
export const CHAPTERS: ChapterInfo[] = [
  {
    num: 1,
    title: '1. The Sensitive Manifold',
    blurb:
      'High-dimensional geometry of sensitive training records projected via fitted PCA (Cyan points).',
    explainerKey: 'boundary',
    layer: 'real',
    canaries: false,
    links: false,
    scanner: false,
    blend: 0,
  },
  {
    num: 2,
    title: '2. Adversarial Canaries',
    blurb:
      'Extreme outlier decoy records (Crimson probes) planted into training data to calibrate empirical leakage bounds.',
    explainerKey: 'canary',
    layer: 'real',
    canaries: true,
    links: false,
    scanner: false,
    blend: 0,
  },
  {
    num: 3,
    title: '3. Differential Privacy Dissolve',
    blurb:
      'Calibrated noise dissolves private data points while preserving statistical interactions in the synthetic cloud (Amber points).',
    explainerKey: 'aim',
    layer: 'both',
    canaries: true,
    links: false,
    scanner: false,
    blend: 0.5,
  },
  {
    num: 4,
    title: '4. Leakage Verification Vectors',
    blurb:
      'Testing whether nearest-neighbor attack vectors (Crimson laser beams) can distinguish decoys from synthetic records.',
    explainerKey: 'ceiling',
    layer: 'both',
    canaries: true,
    links: true,
    scanner: true,
    blend: 0.8,
  },
  {
    num: 5,
    title: '5. Certified Equilibrium',
    blurb: 'Tamper-evident release state with bounded leakage proof and certified audit ceiling.',
    explainerKey: 'epsilon',
    layer: 'both',
    canaries: true,
    links: true,
    scanner: false,
    blend: 1,
  },
]
