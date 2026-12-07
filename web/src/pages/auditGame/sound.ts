/* Short synthesised tones for "Play the audit". No audio files; silent where Web Audio is
 * missing (tests, old browsers) or when the player has muted the page.
 */

type AudioCtor = typeof AudioContext

let context: AudioContext | null = null
let muted = false

export function setMuted(value: boolean): void {
  muted = value
}

function audio(): AudioContext | null {
  if (muted || typeof window === 'undefined') return null
  const Ctor: AudioCtor | undefined =
    window.AudioContext ?? (window as unknown as { webkitAudioContext?: AudioCtor }).webkitAudioContext
  if (!Ctor) return null
  try {
    context ??= new Ctor()
    return context
  } catch {
    return null
  }
}

function tone(frequency: number, seconds: number, type: OscillatorType, gain: number, delay = 0) {
  const ctx = audio()
  if (!ctx) return
  const start = ctx.currentTime + delay
  const osc = ctx.createOscillator()
  const amp = ctx.createGain()
  osc.type = type
  osc.frequency.setValueAtTime(frequency, start)
  amp.gain.setValueAtTime(0, start)
  amp.gain.linearRampToValueAtTime(gain, start + 0.01)
  amp.gain.exponentialRampToValueAtTime(0.0001, start + seconds)
  osc.connect(amp).connect(ctx.destination)
  osc.start(start)
  osc.stop(start + seconds + 0.02)
}

export const sfx = {
  click: () => tone(420, 0.05, 'triangle', 0.04),
  /** paper sliding out of the machine or into a tray */
  paper: () => {
    tone(900, 0.09, 'sawtooth', 0.012)
    tone(1400, 0.12, 'sawtooth', 0.01, 0.04)
  },
  /** one tooth of the crank's ratchet */
  ratchet: () => tone(180, 0.035, 'square', 0.035),
  /** a rubber stamp coming down */
  stamp: () => {
    tone(70, 0.16, 'sine', 0.16)
    tone(240, 0.04, 'square', 0.03)
  },
  coin: () => {
    tone(1900, 0.09, 'sine', 0.04)
    tone(2600, 0.14, 'sine', 0.03, 0.03)
  },
  good: () => {
    tone(660, 0.1, 'sine', 0.05)
    tone(880, 0.16, 'sine', 0.05, 0.09)
  },
  bad: () => tone(150, 0.2, 'sawtooth', 0.04),
  /** the scale tipping past the promise */
  crack: () => {
    tone(90, 0.45, 'sawtooth', 0.07)
    tone(1300, 0.07, 'square', 0.03)
  },
}
