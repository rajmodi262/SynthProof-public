export type CloudLayer = 'both' | 'real' | 'synthetic'
export type CameraView = 'orbit' | 'top' | 'side' | 'cinematic'
export type InspectionMode = 'both' | 'real' | 'synthetic' | 'canaries' | 'split'
export type PointKind = 'real' | 'synthetic' | 'canary'
export type PresentationChapter = 1 | 2 | 3 | 4 | 5

export interface ChapterInfo {
  num: PresentationChapter
  title: string
  blurb: string
  explainerKey: string
  layer: CloudLayer
  canaries: boolean
  links: boolean
  scanner: boolean
  blend: number // 0 = 100% real, 1 = 100% synth
}

/** What the floating card says about the cluster a viewer clicked. */
export interface InspectedDetail {
  type: PointKind
  title: string
  color: string
  count: number
  description: string
}

/** The layer callbacks the chamber drives on its parent. */
export interface LayerCallbacks {
  onLayerChange?: (layer: CloudLayer) => void
  onToggleCanaries?: (show: boolean) => void
  onToggleLinks?: (show: boolean) => void
}
