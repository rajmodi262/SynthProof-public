import { Suspense, lazy } from 'react'
import type { EChartProps } from './EChartImpl'
import { useNearViewport } from '../WhenVisible'

// ECharts (~570 kB) is fetched only when a chart first renders, so it is off the critical path
// to first paint. On Lighthouse's mobile profile it was the largest script blocking the
// first render of the console.
const EChartImpl = lazy(() => import('./EChartImpl'))

// And a chart renders only once it is near the viewport. The epsilon gauge sits at the top of the
// right rail, which on a phone is below the controls and the chamber, yet it pulled the whole
// echarts chunk (192 kB gzipped) into the first load. The placeholder is the chart's own box, so
// nothing moves when the chart arrives.
export function EChart(props: EChartProps) {
  const [ref, near] = useNearViewport<HTMLDivElement>()
  const box = (
    <div
      ref={near ? undefined : ref}
      className={`relative w-full ${props.className || ''}`}
      style={props.style}
    />
  )
  if (!near) return box
  return (
    <Suspense fallback={box}>
      <EChartImpl {...props} />
    </Suspense>
  )
}
