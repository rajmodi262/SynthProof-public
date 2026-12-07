/* The parts of the auditor's desk that set the scene rather than run the audit: the typed case
 * label that opens it, the cork strip where finished steps get pinned, the red-pencil marks, the
 * props lying on the blotter, and the case file that closes it.
 *
 * Every figure about a real library still comes from data.generated.json.
 */
import { useEffect, useState, type ReactNode } from 'react'

import data from './data.generated.json'

/* ------------------------------------------------------------------ stamp ink */

/** One SVG filter shared by every rubber stamp on the desk: rough edges and patchy ink. */
export function InkDefs() {
  return (
    <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
      <filter id="desk-ink" x="-10%" y="-25%" width="120%" height="150%">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="2" seed="3" result="grain" />
        <feDisplacementMap in="SourceGraphic" in2="grain" scale="2.2" result="rough" />
        <feTurbulence type="fractalNoise" baseFrequency="0.3" numOctaves="1" seed="8" result="blot" />
        <feColorMatrix in="blot" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -3.2 2.3" result="patch" />
        <feComposite in="rough" in2="patch" operator="in" />
      </filter>
    </svg>
  )
}

/* ------------------------------------------------------------------ red pencil */

/** Words circled (right) or struck through (wrong) by a red pencil that draws itself. */
export function Marked({ right, children }: { right: boolean; children: ReactNode }) {
  return (
    <span className={`marked ${right ? 'ok' : 'no'}`}>
      {children}
      <svg viewBox="0 0 100 40" preserveAspectRatio="none" aria-hidden="true">
        {right ? (
          <path pathLength={1} d="M7 23 C3 9 38 2 68 4 C97 6 100 29 62 36 C30 41 2 35 5 19 C8 9 22 5 34 6" />
        ) : (
          <path pathLength={1} d="M1 23 C18 15 30 27 48 19 S80 25 99 16" />
        )}
      </svg>
    </span>
  )
}

/** A pencilled tick or cross. */
export function PencilMark({ ok }: { ok: boolean }) {
  return (
    <svg className={`pencil-mark ${ok ? 'ok' : 'no'}`} viewBox="0 0 24 20" aria-hidden="true">
      {ok ? (
        <path pathLength={1} d="M3 11 L9 17 L21 3" />
      ) : (
        <>
          <path pathLength={1} d="M4 4 L20 17" />
          <path pathLength={1} d="M20 4 L5 17" style={{ animationDelay: '0.45s' }} />
        </>
      )}
    </svg>
  )
}

/* ------------------------------------------------------------------ the cork strip */

const PINS: { label: string; line: string; glyph: ReactNode }[] = [
  {
    label: 'word filed',
    line: 'You hid a secret word among 300 private records.',
    glyph: (
      <>
        <rect x="5" y="4" width="20" height="12" />
        <line x1="9" y1="10" x2="21" y2="10" />
      </>
    ),
  },
  {
    label: 'it came out',
    line: 'It came out in the fake data, despite the privacy promise.',
    glyph: (
      <>
        <circle cx="12" cy="9" r="6" />
        <line x1="17" y1="13" x2="25" y2="19" />
      </>
    ),
  },
  {
    label: 'lid lifted',
    line: 'Under the lid: the list of words is copied with no protection.',
    glyph: (
      <>
        <rect x="6" y="9" width="18" height="9" />
        <line x1="6" y1="9" x2="21" y2="2" />
      </>
    ),
  },
  {
    label: 'six traps set',
    line: 'So we set a trap: made-up words, marked like banknotes.',
    glyph: (
      <>
        <circle cx="15" cy="4" r="3" />
        <rect x="13" y="7" width="4" height="5" />
        <rect x="7" y="12" width="16" height="5" />
      </>
    ),
  },
  {
    label: 'coins tossed',
    line: 'A coin decided which marked words went in.',
    glyph: (
      <>
        <circle cx="10" cy="10" r="6" />
        <circle cx="20" cy="10" r="6" />
      </>
    ),
  },
  {
    label: 'trap sprung',
    line: 'Only the ones that went in came out. Every guess was right.',
    glyph: (
      <>
        <path d="M8 3 H22 L19 9 H11 Z" />
        <line x1="11" y1="12" x2="8" y2="18" />
        <line x1="15" y1="12" x2="15" y2="19" />
        <line x1="19" y1="12" x2="22" y2="18" />
      </>
    ),
  },
  {
    label: 'promise broken',
    line: 'Enough right guesses prove that the promise is broken.',
    glyph: (
      <>
        <line x1="4" y1="6" x2="26" y2="13" />
        <line x1="15" y1="9" x2="15" y2="18" />
        <line x1="9" y1="18" x2="21" y2="18" />
      </>
    ),
  },
  {
    label: '13 checked',
    line: 'Real libraries that anyone can download do the same.',
    glyph: <path d="M4 5 H12 L14 7 H26 V17 H4 Z" />,
  },
  {
    label: 'repair held',
    line: 'Declaring the list in advance repairs it. We sent that repair to the maintainers.',
    glyph: <path d="M5 11 L12 17 L25 3" />,
  },
]

export const PIN_COUNT = PINS.length

/** Finished steps, pinned up one by one as small snapshots. */
export function Corkboard({ done }: { done: boolean[] }) {
  const count = done.filter(Boolean).length
  return (
    <ol className="pins" aria-label={`Steps finished: ${count} of ${PINS.length}`}>
      {PINS.map((pin, i) =>
        done[i] ? (
          <li key={pin.label} className="pin">
            <svg viewBox="0 0 30 20" aria-hidden="true">
              {pin.glyph}
            </svg>
            <span>{pin.label}</span>
          </li>
        ) : (
          <li key={pin.label} className="pin empty" aria-hidden="true" />
        ),
      )}
    </ol>
  )
}

/* ------------------------------------------------------------------ props on the blotter */

/** Things lying under the machine. The calendar shows the evaluation day and counts the steps. */
export function DeskProps({ done, total }: { done: number; total: number }) {
  return (
    <div className="props">
      <span className="coffee-ring" aria-hidden="true" />
      <div className="calendar" role="img" aria-label={`Desk calendar, 28 November 2026. Step ${done} of ${total}`}>
        <b>Nov 2026</b>
        <strong>28</strong>
        <span>Saturday</span>
        <em>
          step {done} of {total}
        </em>
      </div>
      <svg className="clips" viewBox="0 0 70 40" aria-hidden="true">
        <path d="M8 30 V12 a6 6 0 0 1 12 0 V28 a4 4 0 0 1 -8 0 V14" />
        <path d="M34 14 L58 8 a6 6 0 0 1 3 12 L40 25 a4 4 0 0 1 -2 -8 L56 13" />
      </svg>
      <svg className="pencil" viewBox="0 0 170 16" aria-hidden="true">
        <rect x="0" y="2" width="14" height="12" rx="3" fill="#d9a3a0" />
        <rect x="14" y="2" width="9" height="12" fill="#b9b9b3" />
        <rect x="23" y="2" width="118" height="12" fill="#c8372d" />
        <rect x="23" y="6" width="118" height="3" fill="#a52a22" />
        <path d="M141 2 L164 8 L141 14 Z" fill="#e8cf9f" />
        <path d="M158 6.4 L170 8 L158 9.6 Z" fill="#7a1f19" />
      </svg>
    </div>
  )
}

/* ------------------------------------------------------------------ the recap film */

/** The pinned snapshots, replayed large with one sentence each, before the case file opens. */
export function Recap({ onDone, onLine }: { onDone: () => void; onLine: (id: string, text: string) => void }) {
  const [at, setAt] = useState(0)
  useEffect(() => {
    onLine(`recap-${at + 1}`, PINS[at].line)
    const timer = window.setTimeout(() => (at + 1 < PINS.length ? setAt(at + 1) : onDone()), 4200)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [at])
  const pin = PINS[at]
  return (
    <div className="report-wrap recap">
      <div className="recap-frame" key={at}>
        <svg viewBox="0 0 30 20" aria-hidden="true">
          {pin.glyph}
        </svg>
        <p>{pin.line}</p>
        <span>
          {at + 1} / {PINS.length}
        </span>
      </div>
      <button type="button" className="recap-skip" onClick={onDone}>
        Skip the recap
      </button>
    </div>
  )
}

/* ------------------------------------------------------------------ words explained on tap */

const GLOSSARY = {
  promise:
    'The promise is a number called epsilon (ε). Smaller means stronger privacy. This machine promises ε = 1.',
  fake: 'Made-up records that follow the patterns of the real ones. Also called synthetic data.',
  noise: 'Random blur added to the counts, like blurring a face in a photo, so no single person stands out.',
  trap: 'Like a bank marking its notes: if a marked note turns up in a shop, you know where it came from.',
  certified: 'Proven by counting correct guesses, with 95% confidence. It needs no look inside the machine.',
  library: 'Free software that anyone can download to make fake data from real records.',
} as const

/** An underlined word; tapping it sticks a one-line explanation above it. */
export function Term({ id, children }: { id: keyof typeof GLOSSARY; children: ReactNode }) {
  const [open, setOpen] = useState(false)
  return (
    <span className="term-wrap">
      <button
        type="button"
        className="term"
        aria-expanded={open}
        onClick={() => setOpen(!open)}
        onBlur={() => setOpen(false)}
      >
        {children}
      </button>
      {open && (
        <span className="sticky" role="note">
          {GLOSSARY[id]}
        </span>
      )}
    </span>
  )
}

/* ------------------------------------------------------------------ the opening */

const SCENES: { line: string; art: ReactNode }[] = [
  {
    line: 'A hospital wants to share its patient records with researchers.',
    art: (
      <>
        <rect x="52" y="30" width="96" height="62" />
        <rect x="44" y="38" width="96" height="62" />
        <rect x="36" y="46" width="96" height="62" />
        <path d="M48 62 h20 M58 52 v20" />
        <line x1="80" y1="58" x2="120" y2="58" />
        <line x1="80" y1="70" x2="112" y2="70" />
        <line x1="48" y1="90" x2="120" y2="90" />
      </>
    ),
  },
  {
    line: 'It cannot share real people. So a machine makes fake records that only look real.',
    art: (
      <>
        <rect x="12" y="52" width="40" height="28" />
        <path d="M56 66 h16 m-6 -5 l6 5 l-6 5" />
        <rect x="76" y="40" width="50" height="52" rx="6" />
        <circle cx="101" cy="66" r="11" />
        <path d="M130 66 h16 m-6 -5 l6 5 l-6 5" />
        <rect x="150" y="52" width="40" height="28" strokeDasharray="4 4" />
      </>
    ),
  },
  {
    line: 'The machine comes with a promise: no real person can be traced.',
    art: (
      <>
        <circle cx="100" cy="62" r="32" />
        <circle cx="100" cy="62" r="24" strokeDasharray="3 4" />
        <path d="M86 62 l10 10 l19 -22" />
        <path d="M82 92 l-8 26 l14 -8 l8 10 l2 -24 M118 92 l8 26 l-14 -8 l-8 10" />
      </>
    ),
  },
  {
    line: 'We checked that promise. Sit down and check it yourself.',
    art: (
      <>
        <rect x="40" y="44" width="96" height="58" />
        <line x1="52" y1="62" x2="110" y2="62" />
        <line x1="52" y1="78" x2="96" y2="78" />
        <circle cx="128" cy="66" r="24" />
        <line x1="146" y1="84" x2="170" y2="110" strokeWidth="6" />
      </>
    ),
  },
]

const LABEL_LINES = [
  'Subject : a machine that makes fake data',
  'Promise : privacy, written as epsilon = 1',
  'Job     : find out if the promise is kept',
  'Tools   : magnifier, stamp, lamp, coins',
]

/** The opening: four short scenes about why this matters, then the typed case label. */
export function TitleCard({
  onDone,
  onWatch,
  narrator,
  onNarrator,
  onLine,
}: {
  onDone: () => void
  onWatch: () => void
  narrator: boolean
  onNarrator: () => void
  onLine: (id: string, text: string) => void
}) {
  const [scene, setScene] = useState(0)
  const [leaving, setLeaving] = useState(false)
  const inStory = scene < SCENES.length

  useEffect(() => {
    if (!inStory) return
    onLine(`opening-${scene + 1}`, SCENES[scene].line)
    const timer = window.setTimeout(() => setScene(scene + 1), 5600)
    return () => window.clearTimeout(timer)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scene, narrator])
  useEffect(() => {
    if (!leaving) return
    const timer = window.setTimeout(onDone, 750)
    return () => window.clearTimeout(timer)
  }, [leaving, onDone])

  return (
    <div className={`title-card ${leaving ? 'leaving' : ''}`}>
      {inStory ? (
        <div className="scene" key={scene}>
          <svg viewBox="0 0 200 130" aria-hidden="true">
            {SCENES[scene].art}
          </svg>
          <p>{SCENES[scene].line}</p>
          <div className="scene-controls">
            <button type="button" onClick={() => setScene(scene + 1)}>
              Next
            </button>
            <button type="button" className="quiet" onClick={() => setScene(SCENES.length)}>
              Skip the introduction
            </button>
            <button type="button" className="quiet" aria-pressed={narrator} onClick={onNarrator}>
              Read aloud: {narrator ? 'on' : 'off'}
            </button>
          </div>
        </div>
      ) : (
        <div className="case-label">
          <span className="tab">Case file</span>
          <p className="where">MIT-WPU · Capstone evaluation · 28 November 2026</p>
          <h1>The auditor&apos;s desk</h1>
          <div className="typed-lines">
            {LABEL_LINES.map((line, i) => (
              <p
                key={line}
                style={{
                  width: `${line.length}ch`,
                  animationDelay: `${0.5 + i * 0.95}s`,
                  animationTimingFunction: `steps(${line.length})`,
                }}
              >
                {line}
              </p>
            ))}
          </div>
          <div className="scene-controls">
            <button type="button" autoFocus onClick={() => setLeaving(true)}>
              Open the case
            </button>
            <button
              type="button"
              className="quiet"
              onClick={() => {
                onWatch()
                setLeaving(true)
              }}
            >
              Watch it play
            </button>
          </div>
          <span className="stamp-mark" aria-hidden="true">
            Audit
          </span>
        </div>
      )}
    </div>
  )
}

/* ------------------------------------------------------------------ the closing case file */

export interface PredictionRow {
  ask: string
  answer: string
  right: boolean
}

const SIGNERS = ['Raj Modi', 'Krishna Renuse', 'Aaditya Kumar Sinha', 'Levinesh G R']
const PAGES = 5

/** The audit report as a manila folder: open the cover, turn the pages, read the signatures. */
export function CaseFile({
  secret,
  predictions,
  fit,
  simple,
  auto,
  onRestart,
}: {
  secret: string
  predictions: PredictionRow[]
  fit: number
  /** plain wording for the figures, in place of the ε notation */
  simple: boolean
  /** watch mode: the folder opens and turns its own pages */
  auto: boolean
  onRestart: () => void
}) {
  const [open, setOpen] = useState(false)
  const [page, setPage] = useState(0)
  const c = data.certified
  const stated = data.stated_epsilon

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (!open) return
      if (e.key === 'ArrowRight') setPage((p) => Math.min(PAGES - 1, p + 1))
      if (e.key === 'ArrowLeft') setPage((p) => Math.max(0, p - 1))
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [open])
  useEffect(() => {
    if (!auto) return
    const timer = window.setTimeout(
      () => (open ? setPage((p) => Math.min(PAGES - 1, p + 1)) : setOpen(true)),
      open ? 7000 : 1800,
    )
    return () => window.clearTimeout(timer)
  }, [auto, open, page])

  const sheet = (i: number, title: string, body: ReactNode) => (
    <section
      className={`cf-page ${i < page ? 'turned' : ''} ${i === page ? 'current' : ''}`}
      style={{ zIndex: PAGES - i }}
      aria-hidden={i !== page}
    >
      <h3>{title}</h3>
      {body}
      <span className="folio">
        {i + 1} / {PAGES}
      </span>
    </section>
  )

  return (
    <div className="report-wrap">
      <div className={`casefile ${open ? 'open' : ''}`} style={{ ['--fit' as string]: fit }}>
        <div className="cf-back">
          <i className="prong" />
          <i className="prong" />
          {sheet(
            0,
            'What you did, and what the project did',
            <>
              <p>
                Filed by the auditor who hid the word “{secret}” in a private table and watched it
                come out.
              </p>
              <table>
                <tbody>
                  <tr>
                    <td>Found your own word on the printout</td>
                    <td>Found one-person values in real published releases</td>
                  </tr>
                  <tr>
                    <td>Stamped cards, tossed coins, swept the lamp</td>
                    <td>plantedbench: planted values with a built-in control</td>
                  </tr>
                  <tr>
                    <td>Weighed correct guesses against the promise</td>
                    <td>A certified lower bound on ε from the output alone</td>
                  </tr>
                  <tr>
                    <td>Swapped the list and failed to break it</td>
                    <td>A repair written, tested and proposed to the library</td>
                  </tr>
                </tbody>
              </table>
            </>,
          )}
          {sheet(
            1,
            simple ? 'Measured on the real libraries' : `Measured on the real libraries, promised ε = ${stated}`,
            <>
            {simple && (
              <p>
                Every one of these promised a privacy loss of at most {stated}. The last column is what
                the audit proved. Higher is worse.
              </p>
            )}
            <table>
              <thead>
                <tr>
                  <th>Setup</th>
                  <th>Guesses correct</th>
                  <th>{simple ? 'Proven privacy loss' : 'Certified ε'}</th>
                </tr>
              </thead>
              <tbody>
                {(
                  [
                    ['smartnoise-synth MST, default', c.smartnoise_mst],
                    ['DataSynthesizer, default', c.datasynthesizer],
                    ['synthcity, default', c.synthcity],
                    ['smartnoise-synth MST, lists declared', c.smartnoise_mst_public_lists],
                    ['DPSynth, list declared', c.dpsynth_declared],
                    ['DPSynth, list read from the data', c.dpsynth_list_from_data],
                  ] as const
                ).map(([name, cell]) => (
                  <tr key={name}>
                    <td>{name}</td>
                    <td>
                      {cell.correct.toLocaleString()} of {cell.guesses.toLocaleString()}
                    </td>
                    <td>{cell.certified.toFixed(2)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            </>,
          )}
          {sheet(
            2,
            'Why this matters',
            <>
              <p>
                Hospitals, banks and public offices hold records they cannot hand out. Fake data made
                from those records is one way to share them, and these libraries are free for anyone
                to download and use for that.
              </p>
              <p>
                A value that belongs to only one person, such as a rare illness or an unusual job
                title, can be copied into the fake data exactly as it was. Anyone who sees it there
                learns that this person was in the private records.
              </p>
              <p>
                The printed promise does not cover that step. Our audit shows it from the output
                alone, so anyone can run the same check without the library&apos;s source code.
              </p>
            </>,
          )}
          {sheet(
            3,
            'What did not go as we predicted',
            <>
              <p>
                We wrote down {data.predictions.total} predictions before running these studies.{' '}
                {data.predictions.held} held. These did not:{' '}
                {data.predictions.not_held.map((item) => `${item.id} (${item.source}: ${item.outcome})`).join('; ')}.
              </p>
              <h3>What happened next</h3>
              <p>
                On 13 November 2026 we reported this to the maintainers of all four libraries and to
                the curators of the public archive we audited. The smartnoise-synth maintainers
                replied the same day and invited a public issue; we filed it with a pull request for
                the repair. The archive&apos;s curators also replied.
              </p>
            </>,
          )}
          {sheet(
            4,
            'Signed',
            <>
              <div className="signatures">
                {SIGNERS.map((name, i) => (
                  <span key={name} style={{ animationDelay: `${0.5 + i * 0.9}s` }}>
                    {name}
                  </span>
                ))}
                <span className="guide" style={{ animationDelay: `${0.7 + SIGNERS.length * 0.9}s` }}>
                  Guide: Dr. Shilpa Sonawani
                </span>
              </div>
              <div className="report-actions">
                <button type="button" onClick={onRestart}>
                  Start again
                </button>
                <a href="#/real-releases">See the evidence</a>
                <a href="#/">Open the console</a>
              </div>
            </>,
          )}
          <div className="cf-nav">
            <button type="button" disabled={!open || page === 0} onClick={() => setPage(page - 1)}>
              Back
            </button>
            <button type="button" disabled={!open || page === PAGES - 1} onClick={() => setPage(page + 1)}>
              Turn the page
            </button>
          </div>
        </div>

        <div className="cf-cover">
          <button type="button" className="cf-front" onClick={() => setOpen(true)} tabIndex={open ? -1 : 0}>
            <span className="cf-tab">Case file</span>
            <span className="cf-sticker">
              <b>Audit report</b>
              SynthProof: the audit of a privacy promise
              <br />
              Hidden word: {secret}
            </span>
            <span className="verdict">Promise broken</span>
            <span className="cf-open">open the file</span>
          </button>
          <div className="cf-inside">
            <h3>What you predicted</h3>
            {predictions.map((row) => (
              <div key={row.ask} className="cf-predict">
                <p>{row.ask}</p>
                <p className="truth">
                  <PencilMark ok={row.right} />
                  {row.answer}
                  <em>{row.right ? 'you called it' : 'you guessed otherwise'}</em>
                </p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  )
}
