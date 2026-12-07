/* The things on the auditor's desk, drawn as SVG: the machine with its crank and lid, the balance
 * scale, the printout with its magnifier, and the tools. Each one is operated directly; none of
 * them is decoration.
 */
import { useRef, useState, type KeyboardEvent, type PointerEvent as ReactPointerEvent } from 'react'

export type Tool = 'glass' | 'lamp' | 'stamp'

/* ------------------------------------------------------------------ the machine */

export function Machine({
  angle,
  canCrank,
  onTurn,
  lidOpen,
  canLift,
  onLift,
  listFromData,
  runs,
  alarm,
  simple,
}: {
  /** crank position in degrees */
  angle: number
  canCrank: boolean
  /** called with the fraction of a turn just made (clockwise only) */
  onTurn: (turns: number) => void
  lidOpen: boolean
  canLift: boolean
  onLift: () => void
  /** which list is in the slot: copied from the records, or declared in advance */
  listFromData: boolean
  /** how many times the generator has run; shown on the counter wheels */
  runs: number
  /** lights the red bulb: the trap has caught something */
  alarm: boolean
  /** plain wording on the plate and the works card */
  simple: boolean
}) {
  const hub = useRef<SVGCircleElement>(null)
  const last = useRef<number | null>(null)

  const pointerAngle = (e: ReactPointerEvent) => {
    const box = hub.current?.getBoundingClientRect()
    if (!box) return 0
    return Math.atan2(e.clientY - (box.top + box.height / 2), e.clientX - (box.left + box.width / 2))
  }
  const down = (e: ReactPointerEvent<SVGGElement>) => {
    if (!canCrank) return
    e.currentTarget.setPointerCapture(e.pointerId)
    last.current = pointerAngle(e)
  }
  const move = (e: ReactPointerEvent<SVGGElement>) => {
    if (last.current === null) return
    const now = pointerAngle(e)
    let delta = now - last.current
    if (delta > Math.PI) delta -= Math.PI * 2
    if (delta < -Math.PI) delta += Math.PI * 2
    last.current = now
    if (delta > 0) onTurn(delta / (Math.PI * 2))
  }
  const up = () => {
    last.current = null
  }
  const key = (e: KeyboardEvent<SVGGElement>) => {
    if (!canCrank) return
    if (e.key === 'Enter' || e.key === ' ' || e.key === 'ArrowRight') {
      e.preventDefault()
      onTurn(0.25)
    }
  }

  return (
    <svg className="machine" viewBox="0 0 400 402" role="group" aria-label="The generator">
      {/* the list of allowed words, sticking out of its slot */}
      <g>
        <rect x="150" y="26" width="100" height="62" fill="#fff" stroke="#24407a" strokeWidth="1.5" />
        <rect x="150" y="26" width="6" height="62" fill="#24407a" />
        <text x="162" y="43" fontSize="9.5" fill="#23262b">
          List of allowed words
        </text>
        <text x="162" y="60" fontSize="10.5" fontWeight="700" fill={listFromData ? '#c8372d' : '#24407a'}>
          {listFromData ? 'copied from' : 'declared'}
        </text>
        <text x="162" y="74" fontSize="10.5" fontWeight="700" fill={listFromData ? '#c8372d' : '#24407a'}>
          {listFromData ? 'the records' : 'in advance'}
        </text>
      </g>
      <rect x="140" y="84" width="120" height="12" rx="3" fill="#0d1c16" />

      {/* body */}
      <rect x="52" y="386" width="46" height="12" rx="3" fill="#0d1c16" />
      <rect x="302" y="386" width="46" height="12" rx="3" fill="#0d1c16" />
      <rect x="30" y="362" width="340" height="28" rx="6" fill="#4c6658" />
      <rect x="36" y="262" width="328" height="106" rx="10" fill="#5d7a6a" stroke="#3b5246" strokeWidth="3" />
      <Works angle={angle} runs={runs} alarm={alarm} />
      <rect x="40" y="92" width="320" height="186" rx="16" fill="#6e8b7b" stroke="#3b5246" strokeWidth="3" />
      <rect x="18" y="150" width="26" height="62" rx="4" fill="#0d1c16" />
      <rect x="356" y="150" width="26" height="62" rx="4" fill="#0d1c16" />
      <text x="31" y="228" fontSize="9" fill="#d9e6dc" textAnchor="middle">
        records in
      </text>
      <text x="369" y="228" fontSize="9" fill="#d9e6dc" textAnchor="middle">
        rows out
      </text>

      {/* rating plate */}
      <rect x="286" y="104" width="62" height="36" rx="3" fill="#b8923f" stroke="#7a5d1f" />
      <text x="317" y="119" fontSize="8" textAnchor="middle" fill="#3b2c0a">
        {simple ? 'privacy promise' : 'privacy budget'}
      </text>
      <text x="317" y="134" fontSize="14" fontWeight="700" textAnchor="middle" fill="#3b2c0a">
        ε = 1
      </text>
      <text x="200" y="266" fontSize="8.5" textAnchor="middle" fill="#dbe7df">
        Demonstration model. Not a real library.
      </text>

      {/* lid: closed, or open onto the works */}
      {lidOpen ? (
        <g className="works-card">
          <rect x="56" y="104" width="216" height="142" rx="5" fill="#f7f4e6" stroke="#3b5246" strokeWidth="2" />
          <text x="66" y="124" fontSize="10.5" fontWeight="700" fill="#23262b">
            1  Read every word off the cards
          </text>
          <ellipse cx="160" cy="120" rx="100" ry="13" fill="none" stroke="#c8372d" strokeWidth="2" />
          <text x="66" y="148" fontSize="10" fill="#c8372d" fontFamily="var(--hand)">
            no noise here: your word gets on the list
          </text>
          <text x="66" y="176" fontSize="10.5" fontWeight="700" fill="#23262b">
            2  Count each word, add noise
          </text>
          <text x="66" y="191" fontSize="9" fill="#55604f">
            {simple ? 'the only step the privacy promise covers' : 'this is the step the ε = 1 promise covers'}
          </text>
          <text x="66" y="218" fontSize="10.5" fontWeight="700" fill="#23262b">
            3  Print rows from the noisy counts
          </text>
          <text x="66" y="233" fontSize="9" fill="#55604f">
            any word on the list can be printed
          </text>
        </g>
      ) : (
        <g
          className="lid"
          role="button"
          tabIndex={canLift ? 0 : -1}
          aria-label="Lift the lid of the machine"
          onClick={() => canLift && onLift()}
          onKeyDown={(e) => {
            if (canLift && (e.key === 'Enter' || e.key === ' ')) {
              e.preventDefault()
              onLift()
            }
          }}
        >
          <rect x="56" y="104" width="216" height="142" rx="5" fill="#7c9a89" stroke="#3b5246" strokeWidth="2" />
          <line x1="56" y1="114" x2="272" y2="114" stroke="#3b5246" strokeWidth="2" />
          <rect x="150" y="226" width="28" height="9" rx="3" fill="#0d1c16" />
          {[130, 150, 170, 190].map((y) => (
            <line key={y} x1="76" y1={y} x2="252" y2={y} stroke="#5d7a6a" strokeWidth="3" strokeLinecap="round" />
          ))}
          {canLift && (
            <text className="hint" x="164" y="218" fontSize="10" textAnchor="middle" fill="#f3e69a" fontFamily="var(--hand)">
              lift here
            </text>
          )}
        </g>
      )}

      {/* crank */}
      <g
        className="crank"
        role="button"
        tabIndex={canCrank ? 0 : -1}
        aria-label="Crank. Drag it round, or press Enter, to turn it"
        aria-disabled={!canCrank}
        onPointerDown={down}
        onPointerMove={move}
        onPointerUp={up}
        onPointerCancel={up}
        onKeyDown={key}
        opacity={canCrank ? 1 : 0.55}
      >
        <circle cx="316" cy="204" r="54" fill="transparent" />
        <circle cx="316" cy="204" r="40" fill="none" stroke="#3b5246" strokeWidth="3" strokeDasharray="3 7" />
        <g transform={`rotate(${angle} 316 204)`}>
          <line x1="316" y1="204" x2="316" y2="166" stroke="#23262b" strokeWidth="9" strokeLinecap="round" />
          <circle cx="316" cy="164" r="12" fill="#b8923f" stroke="#7a5d1f" strokeWidth="2" />
        </g>
        <circle ref={hub} cx="316" cy="204" r="9" fill="#23262b" />
      </g>
    </svg>
  )
}

/* ------------------------------------------------------------------ the works under the machine */

function gearPath(cx: number, cy: number, radius: number, teeth: number): string {
  const step = (Math.PI * 2) / teeth
  const points: string[] = []
  for (let i = 0; i < teeth; i += 1) {
    const a = i * step
    for (const [frac, r] of [
      [0, radius - 5],
      [0.18, radius],
      [0.46, radius],
      [0.64, radius - 5],
    ] as const) {
      const t = a + frac * step
      points.push(`${(cx + Math.cos(t) * r).toFixed(1)} ${(cy + Math.sin(t) * r).toFixed(1)}`)
    }
  }
  return `M ${points.join(' L ')} Z`
}

const GEARS = [
  { cx: 96, cy: 326, r: 27, teeth: 12, ratio: 1, fill: '#b8923f' },
  { cx: 131, cy: 303, r: 19, teeth: 8, ratio: -1.5, fill: '#8f7230' },
  { cx: 168, cy: 316, r: 23, teeth: 10, ratio: 1.2, fill: '#c9a650' },
].map((gear) => ({ ...gear, d: gearPath(gear.cx, gear.cy, gear.r, gear.teeth) }))

/** The plinth: gears behind glass that turn with the crank, a run counter, and the trap bulb. */
function Works({ angle, runs, alarm }: { angle: number; runs: number; alarm: boolean }) {
  const digits = String(Math.min(9999, runs)).padStart(4, '0').split('').map(Number)
  return (
    <g>
      <clipPath id="gear-glass">
        <rect x="56" y="282" width="150" height="72" rx="8" />
      </clipPath>
      <rect x="56" y="282" width="150" height="72" rx="8" fill="#12241d" stroke="#3b5246" strokeWidth="3" />
      <g clipPath="url(#gear-glass)">
        {GEARS.map((gear) => (
          <g key={gear.cx} transform={`rotate(${(angle * gear.ratio) % 360} ${gear.cx} ${gear.cy})`}>
            <path d={gear.d} fill={gear.fill} stroke="#5c4514" strokeWidth="1" />
            <circle cx={gear.cx} cy={gear.cy} r={gear.r * 0.42} fill="#12241d" />
            <circle cx={gear.cx} cy={gear.cy} r="3" fill="#e2c675" />
            <line x1={gear.cx} y1={gear.cy} x2={gear.cx + gear.r * 0.4} y2={gear.cy} stroke="#e2c675" strokeWidth="1.5" />
          </g>
        ))}
        <path d="M56 282 L120 282 L78 354 L56 354 Z" fill="rgba(255,255,255,0.07)" />
      </g>

      <clipPath id="counter-window">
        <rect x="222" y="300" width="72" height="26" />
      </clipPath>
      <rect x="218" y="296" width="80" height="34" rx="3" fill="#b8923f" stroke="#7a5d1f" />
      <rect x="222" y="300" width="72" height="26" fill="#f7f4e6" />
      <g clipPath="url(#counter-window)" className="counter">
        {digits.map((digit, i) => (
          <g key={i} style={{ transform: `translateY(${-digit * 26}px)` }}>
            {[0, 1, 2, 3, 4, 5, 6, 7, 8, 9].map((n) => (
              <text key={n} x={231 + i * 18} y={319 + n * 26} fontSize="17" fontWeight="700" textAnchor="middle" fill="#23262b">
                {n}
              </text>
            ))}
          </g>
        ))}
        {[1, 2, 3].map((i) => (
          <line key={i} x1={222 + i * 18} y1="300" x2={222 + i * 18} y2="326" stroke="#b9b39a" />
        ))}
      </g>
      <text x="258" y="346" fontSize="9" textAnchor="middle" fill="#dbe7df">
        runs so far
      </text>

      <rect x="321" y="322" width="18" height="10" rx="2" fill="#0d1c16" />
      <circle className={`bulb ${alarm ? 'on' : ''}`} cx="330" cy="312" r="12" fill={alarm ? '#ff4a3d' : '#5a2a26'} stroke="#0d1c16" strokeWidth="2" />
      <circle cx="326" cy="307" r="3" fill="rgba(255,255,255,0.45)" />
      <text x="330" y="346" fontSize="9" textAnchor="middle" fill="#dbe7df">
        trap
      </text>
    </g>
  )
}

/* ------------------------------------------------------------------ the scale */

function onArc(value: number, radius: number): [number, number] {
  const angle = (-200 + (Math.min(7, Math.max(0, value)) / 7) * 220) * (Math.PI / 180)
  return [230 + Math.cos(angle) * radius, 118 + Math.sin(angle) * radius]
}

export function Scale({
  certified,
  stated,
  ceiling,
  correct,
  guesses,
  simple,
}: {
  certified: number
  stated: number
  ceiling: number
  correct: number
  guesses: number
  simple: boolean
}) {
  const tilt = Math.max(-8, Math.min(11, (certified - stated) * 6))
  const rad = (tilt * Math.PI) / 180
  const left: [number, number] = [230 - Math.cos(rad) * 150, 150 - Math.sin(rad) * 150]
  const right: [number, number] = [230 + Math.cos(rad) * 150, 150 + Math.sin(rad) * 150]
  const weights = Math.min(12, Math.ceil(correct / 5))
  const [nx, ny] = onArc(certified, 74)
  const [px, py] = onArc(stated, 92)
  const [px2, py2] = onArc(stated, 70)
  const [cx, cy] = onArc(ceiling, 82)
  return (
    <svg className="scale" viewBox="0 0 460 330" role="img" aria-label={`Certified epsilon at least ${certified.toFixed(2)}; promised ${stated}`}>
      {/* dial */}
      <path d={`M ${onArc(0, 82).join(' ')} A 82 82 0 1 1 ${onArc(7, 82).join(' ')}`} fill="#fbfaf2" stroke="#23262b" strokeWidth="2" />
      {[0, 1, 2, 3, 4, 5, 6, 7].map((n) => {
        const [x0, y0] = onArc(n, 82)
        const [x1, y1] = onArc(n, 72)
        const [tx, ty] = onArc(n, 60)
        return (
          <g key={n}>
            <line x1={x0} y1={y0} x2={x1} y2={y1} stroke="#23262b" strokeWidth="1.5" />
            <text x={tx} y={ty + 3} fontSize="9" textAnchor="middle" fill="#23262b">
              {n}
            </text>
          </g>
        )
      })}
      <line x1={px} y1={py} x2={px2} y2={py2} stroke="#c8372d" strokeWidth="3" />
      <text x={px - 6} y={py - 4} fontSize="9" textAnchor="end" fill="#f3e69a" fontFamily="var(--hand)">
        promised
      </text>
      {guesses > 0 && <circle cx={cx} cy={cy} r="3.5" fill="#b8923f" stroke="#23262b" />}
      <line x1="230" y1="118" x2={nx} y2={ny} stroke="#24407a" strokeWidth="3" strokeLinecap="round" />
      <circle cx="230" cy="118" r="5" fill="#23262b" />

      {/* balance */}
      <rect x="224" y="124" width="12" height="150" fill="#b8923f" stroke="#7a5d1f" />
      <rect x="150" y="272" width="160" height="16" rx="3" fill="#7a5d1f" />
      <line x1={left[0]} y1={left[1]} x2={right[0]} y2={right[1]} stroke="#23262b" strokeWidth="6" strokeLinecap="round" />
      {[left, right].map(([x, y], i) => (
        <g key={i}>
          <line x1={x} y1={y} x2={x - 34} y2={y + 60} stroke="#23262b" strokeWidth="1.5" />
          <line x1={x} y1={y} x2={x + 34} y2={y + 60} stroke="#23262b" strokeWidth="1.5" />
          <path d={`M ${x - 40} ${y + 60} Q ${x} ${y + 78} ${x + 40} ${y + 60} Z`} fill="#b8923f" stroke="#7a5d1f" />
        </g>
      ))}
      <rect x={left[0] - 20} y={left[1] + 34} width="40" height="26" rx="2" fill="#4c6658" stroke="#23262b" />
      <text x={left[0]} y={left[1] + 51} fontSize="9" textAnchor="middle" fill="#fbfaf2">
        {simple ? 'promise' : `ε = ${stated}`}
      </text>
      <text x={left[0]} y={left[1] + 96} fontSize="10" textAnchor="middle" fill="#cfe0d5" fontFamily="var(--hand)">
        what the promise allows
      </text>
      {Array.from({ length: weights }, (_, i) => (
        <rect
          key={i}
          x={right[0] - 26 + (i % 4) * 13}
          y={right[1] + 50 - Math.floor(i / 4) * 11}
          width="11"
          height="9"
          fill="#5b2a86"
          stroke="#23262b"
          strokeWidth="0.8"
        />
      ))}
      <text x={right[0]} y={right[1] + 96} fontSize="10" textAnchor="middle" fill="#cfe0d5" fontFamily="var(--hand)">
        correct guesses
      </text>
      <text x="230" y="314" fontSize="15" fontWeight="700" textAnchor="middle" fill="#f3e69a">
        {simple ? `privacy loss: at least ${certified.toFixed(2)}` : `certified ε ≥ ${certified.toFixed(2)}`}
      </text>
      <text x="230" y="328" fontSize="9.5" textAnchor="middle" fill="#cfe0d5">
        {correct} of {guesses} guesses correct{simple ? `. Promised: at most ${stated}` : ''}
      </text>
    </svg>
  )
}

/* ------------------------------------------------------------------ the printout */

function Rows({
  rows,
  secret,
  canaries,
  found,
  mineFound,
  onPick,
}: {
  rows: string[]
  secret: string
  canaries: Set<string>
  found: Set<string>
  mineFound: boolean
  onPick?: (word: string) => void
}) {
  return (
    <div className="rows">
      {rows.map((word, i) => {
        const rare = word === secret || canaries.has(word)
        if (!rare) return <span key={i}>{word}</span>
        const cls = [
          'rare',
          canaries.has(word) ? 'canary' : '',
          found.has(word) ? 'found' : '',
          word === secret && mineFound ? 'mine-found' : '',
        ].join(' ')
        return (
          <button
            key={i}
            type="button"
            className={cls}
            data-word={word}
            tabIndex={onPick ? 0 : -1}
            onClick={() => onPick?.(word)}
          >
            {word}
          </button>
        )
      })}
    </div>
  )
}

export function Printout({
  rows,
  secret,
  canaries,
  found,
  mineFound,
  feed,
  tool,
  onPick,
  onSweep,
  onLens,
}: {
  rows: string[]
  secret: string
  canaries: Set<string>
  found: Set<string>
  mineFound: boolean
  /** how much of the sheet has come out of the machine, 0 to 1 */
  feed: number
  tool: Tool | null
  onPick: (word: string) => void
  /** words passed over by the lamp */
  onSweep: (words: string[]) => void
  /** true while the magnifier or lamp is over the sheet, so the loose tool icon can hide */
  onLens: (over: boolean) => void
}) {
  const sheet = useRef<HTMLDivElement>(null)
  const [at, setAt] = useState<{ x: number; y: number; w: number } | null>(null)
  const optical = tool === 'glass' || tool === 'lamp'
  const zoom = 2.6

  const move = (e: ReactPointerEvent<HTMLDivElement>) => {
    const el = sheet.current
    if (!el || !optical) return
    const box = el.getBoundingClientRect()
    // The desk is scaled to fit the window; work in the sheet's own unscaled units.
    const k = box.width / el.offsetWidth || 1
    setAt({ x: (e.clientX - box.left) / k, y: (e.clientY - box.top) / k, w: el.offsetWidth })
    if (tool === 'lamp') {
      const hit: string[] = []
      el.querySelectorAll<HTMLElement>('.rows .canary').forEach((node) => {
        const r = node.getBoundingClientRect()
        const dx = r.left + r.width / 2 - e.clientX
        const dy = r.top + r.height / 2 - e.clientY
        if (dx * dx + dy * dy < 62 * 62 * k * k && node.dataset.word) hit.push(node.dataset.word)
      })
      if (hit.length) onSweep(hit)
    }
  }

  const body = (interactive: boolean) => (
    <>
      <h3>Synthetic release, 1 in 5 rows shown</h3>
      <Rows
        rows={rows}
        secret={secret}
        canaries={canaries}
        found={found}
        mineFound={mineFound}
        onPick={interactive ? onPick : undefined}
      />
    </>
  )

  return (
    <div
      className={`printout-wrap ${feed >= 1 ? 'fed' : ''}`}
      onPointerMove={move}
      onPointerEnter={() => onLens(true)}
      onPointerLeave={() => {
        setAt(null)
        onLens(false)
      }}
    >
      <div
        ref={sheet}
        className="printout"
        style={{ clipPath: `inset(0 0 ${Math.round((1 - feed) * 100)}% 0)` }}
      >
        {body(true)}
      </div>
      {optical && at && feed >= 1 && (
        <div className={`lens ${tool === 'lamp' ? 'lamp' : ''}`} style={{ left: at.x, top: at.y }} aria-hidden="true">
          <div
            className="printout"
            style={{
              width: at.w,
              transform: `scale(${zoom})`,
              left: -at.x * zoom + 78,
              top: -at.y * zoom + 78,
            }}
          >
            {body(false)}
          </div>
        </div>
      )}
    </div>
  )
}

/* ------------------------------------------------------------------ tools */

export function ToolIcon({ tool }: { tool: Tool | 'cup' }) {
  if (tool === 'glass')
    return (
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <line x1="38" y1="38" x2="58" y2="58" stroke="#2b2b2b" strokeWidth="8" strokeLinecap="round" />
        <circle cx="26" cy="26" r="18" fill="rgba(221,235,216,0.35)" stroke="#2b2b2b" strokeWidth="5" />
        <circle cx="26" cy="26" r="21" fill="none" stroke="#b8923f" strokeWidth="1.5" />
      </svg>
    )
  if (tool === 'lamp')
    return (
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <rect x="24" y="30" width="16" height="30" rx="4" fill="#2b2b2b" />
        <path d="M14 30 L50 30 L44 10 L20 10 Z" fill="#3a1d57" stroke="#2b2b2b" strokeWidth="2" />
        <path d="M18 8 L46 8" stroke="#c58bff" strokeWidth="5" strokeLinecap="round" />
      </svg>
    )
  if (tool === 'stamp')
    return (
      <svg viewBox="0 0 64 64" aria-hidden="true">
        <circle cx="32" cy="12" r="9" fill="#7a2b25" />
        <rect x="27" y="18" width="10" height="20" fill="#7a2b25" />
        <rect x="12" y="38" width="40" height="13" rx="2" fill="#2b2b2b" />
        <rect x="14" y="51" width="36" height="5" fill="#5b2a86" />
      </svg>
    )
  return (
    <svg viewBox="0 0 64 64" aria-hidden="true">
      <path d="M14 22 L50 22 L45 58 L19 58 Z" fill="#5a3b22" stroke="#2b2b2b" strokeWidth="2" />
      <circle cx="24" cy="18" r="8" fill="#b8923f" stroke="#7a5d1f" />
      <circle cx="38" cy="14" r="8" fill="#d6b257" stroke="#7a5d1f" />
    </svg>
  )
}
