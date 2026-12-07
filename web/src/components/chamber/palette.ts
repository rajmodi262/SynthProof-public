import { useEffect, useMemo, useState } from 'react'
import * as THREE from 'three'

/** Theme-Adaptive High-Contrast Color Palette for Unmistakable Distinction */
export const PALETTE = {
  dark: {
    real: new THREE.Color('#38BDF8'), // Electric Sky Blue (#38BDF8)
    realHex: '#38BDF8',
    realGlow: 'rgba(56, 189, 248, 0.4)',
    synth: new THREE.Color('#FACC15'), // Radiant Bright Yellow (#FACC15)
    synthHex: '#FACC15',
    synthGlow: 'rgba(250, 204, 21, 0.4)',
    canary: new THREE.Color('#FF2E55'), // Laser Crimson Red (#FF2E55)
    canaryHex: '#FF2E55',
    canaryGlow: 'rgba(255, 46, 85, 0.5)',
    grid: '#8A5A2B',
    gridFloor: '#2A241B',
    beam: '#FF2E55',
    scanner: new THREE.Color('#38BDF8'),
  },
  light: {
    real: new THREE.Color('#0284C7'), // Rich Cobalt Blue
    realHex: '#0284C7',
    realGlow: 'rgba(2, 132, 199, 0.3)',
    synth: new THREE.Color('#EAB308'), // Bright Golden Yellow
    synthHex: '#EAB308',
    synthGlow: 'rgba(234, 179, 8, 0.3)',
    canary: new THREE.Color('#DC2626'), // Vivid Crimson Red
    canaryHex: '#DC2626',
    canaryGlow: 'rgba(220, 38, 38, 0.4)',
    grid: '#8A5A2B',
    gridFloor: '#DED6C7',
    beam: '#DC2626',
    scanner: new THREE.Color('#C08A4E'),
  },
}

export type ChamberPalette = (typeof PALETTE)['dark']

/** Points drawn per cloud; larger clouds are subsampled to this many. */
export const CAPACITY = 6000

/** Hook to detect active dark mode */
export function useIsDarkMode() {
  const [isDark, setIsDark] = useState(() => {
    if (typeof document === 'undefined') return true
    return document.documentElement.getAttribute('data-theme') !== 'light'
  })

  useEffect(() => {
    const checkTheme = () => {
      setIsDark(document.documentElement.getAttribute('data-theme') !== 'light')
    }
    const observer = new MutationObserver(checkTheme)
    observer.observe(document.documentElement, {
      attributes: true,
      attributeFilter: ['data-theme', 'class'],
    })
    return () => observer.disconnect()
  }, [])

  return isDark
}

/** Generates smooth circular antialiased point particle texture */
export function useCircleParticleTexture() {
  return useMemo(() => {
    if (typeof document === 'undefined') return null
    const canvas = document.createElement('canvas')
    canvas.width = 64
    canvas.height = 64
    const ctx = canvas.getContext('2d')
    if (!ctx) return null
    ctx.clearRect(0, 0, 64, 64)
    const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 30)
    gradient.addColorStop(0, 'rgba(255, 255, 255, 1)')
    gradient.addColorStop(0.85, 'rgba(255, 255, 255, 0.95)')
    gradient.addColorStop(1, 'rgba(255, 255, 255, 0)')
    ctx.fillStyle = gradient
    ctx.beginPath()
    ctx.arc(32, 32, 30, 0, Math.PI * 2)
    ctx.fill()
    const tex = new THREE.CanvasTexture(canvas)
    tex.needsUpdate = true
    return tex
  }, [])
}
