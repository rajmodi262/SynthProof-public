import { useEffect, useRef, useState, type ReactNode } from 'react'

/**
 * True once the element behind the returned ref comes within `margin` of the viewport, and true
 * from then on. Where IntersectionObserver does not exist (jsdom, very old browsers) it is true
 * from the first render, so nothing is ever hidden for want of an observer.
 */
export function useNearViewport<T extends Element>(margin = '200px') {
  const [seen, setSeen] = useState(() => typeof IntersectionObserver === 'undefined')
  const ref = useRef<T>(null)
  useEffect(() => {
    if (seen || !ref.current) return
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) setSeen(true)
      },
      { rootMargin: margin },
    )
    io.observe(ref.current)
    return () => io.disconnect()
  }, [seen, margin])
  return [ref, seen] as const
}

// Mounts its children once they come within 200 px of the viewport, and keeps them mounted.
// On a phone the 3D chamber sits below the controls, and starting three.js at load cost 2.5 s
// of main-thread time on Lighthouse's mobile profile for a canvas no one could see yet.
export function WhenVisible({
  children,
  placeholder,
}: {
  children: ReactNode
  placeholder: ReactNode
}) {
  const [ref, seen] = useNearViewport<HTMLDivElement>()
  return seen ? <>{children}</> : <div ref={ref}>{placeholder}</div>
}
