/* The narrator. For each line it first tries the team's own recording at
 * narration/<id>.mp3 (put the files in web/public/narration/). Where a recording is missing it
 * falls back to the browser's built-in speech, so nothing is downloaded. Silent in tests and in
 * browsers with neither.
 */

let playing: HTMLAudioElement | null = null

function speak(text: string): void {
  if (typeof window === 'undefined' || !('speechSynthesis' in window)) return
  const line = new SpeechSynthesisUtterance(text)
  line.rate = 0.95
  window.speechSynthesis.cancel()
  window.speechSynthesis.speak(line)
}

export function hush(): void {
  playing?.pause()
  playing = null
  if (typeof window !== 'undefined' && 'speechSynthesis' in window) window.speechSynthesis.cancel()
}

/** Say one line: the recording named by `id` if it exists, the browser's voice otherwise. */
export function say(id: string, text: string): void {
  hush()
  if (typeof Audio === 'undefined') return
  const clip = new Audio(`${import.meta.env.BASE_URL}narration/${id}.mp3`)
  playing = clip
  let fellBack = false
  const fallBack = () => {
    if (fellBack || playing !== clip) return
    fellBack = true
    playing = null
    speak(text)
  }
  clip.addEventListener('error', fallBack, { once: true })
  clip.play().catch(fallBack)
}
