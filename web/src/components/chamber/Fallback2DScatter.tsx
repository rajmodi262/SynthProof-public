/* The chamber without WebGL: the same three point sets as a 2D ECharts scatter. */
import { useMemo } from 'react'
import type { EChartsOption } from 'echarts'
import { EChart } from '../charts/EChart'
import type { Cloud } from '@/types'
import type { PALETTE } from './palette'
import type { CloudLayer } from './types'

/** 2D Fallback Scatter Chart via ECharts with High-Contrast Colors */
export function Fallback2DScatter({
  cloud,
  layer,
  showCanaries,
  palette,
  onPointClick,
}: {
  cloud: Cloud | null
  layer: CloudLayer
  showCanaries: boolean
  palette: (typeof PALETTE)['dark']
  onPointClick?: (type: 'real' | 'synthetic' | 'canary') => void
}) {
  const option: EChartsOption = useMemo(() => {
    const series: any[] = []

    if (cloud && (layer === 'both' || layer === 'real')) {
      series.push({
        name: 'Real sensitive record',
        type: 'scatter',
        symbolSize: 6,
        data: cloud.real.map((p) => [p[0], p[1]]),
        itemStyle: { color: palette.realHex, opacity: 0.8 },
      })
    }

    if (cloud && (layer === 'both' || layer === 'synthetic')) {
      series.push({
        name: 'DP synthetic cloud',
        type: 'scatter',
        symbolSize: 6,
        data: cloud.synthetic.map((p) => [p[0], p[1]]),
        itemStyle: { color: palette.synthHex, opacity: 0.85 },
      })
    }

    if (cloud && showCanaries) {
      series.push({
        name: 'Adversarial canary decoy',
        type: 'scatter',
        symbolSize: 12,
        data: cloud.canaries.map((p) => [p[0], p[1]]),
        itemStyle: { color: palette.canaryHex, opacity: 1.0 },
      })
    }

    return {
      grid: { left: 40, right: 30, top: 40, bottom: 40 },
      tooltip: {
        trigger: 'item',
        formatter: (params: any) =>
          `<strong>${params.seriesName}</strong><br/>PCA: [${params.value[0]?.toFixed(2)}, ${params.value[1]?.toFixed(2)}]`,
      },
      legend: {
        textStyle: { color: '#8A5A2B', fontFamily: 'monospace' },
        top: 10,
      },
      xAxis: { type: 'value', splitLine: { lineStyle: { color: palette.gridFloor } } },
      yAxis: { type: 'value', splitLine: { lineStyle: { color: palette.gridFloor } } },
      series,
    }
  }, [cloud, layer, showCanaries, palette])

  return (
    <div className="flex h-full w-full flex-col items-center justify-center p-4">
      <div className="mb-2 font-mono text-xs text-muted">
        2D Dimensionality Projection (Orthogonal PCA)
      </div>
      <div className="h-full w-full">
        <EChart
          option={option}
          className="h-full w-full"
          onEvents={{
            click: (params: any) => {
              if (params.seriesName?.includes('Real')) onPointClick?.('real')
              else if (params.seriesName?.includes('synthetic')) onPointClick?.('synthetic')
              else if (params.seriesName?.includes('canary')) onPointClick?.('canary')
            },
          }}
        />
      </div>
    </div>
  )
}
