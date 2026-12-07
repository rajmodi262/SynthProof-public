/* The auditor's desk (#/play): the project as something you do with your hands, in about three
 * minutes. You file a record card of your own, crank a demonstration generator, find your word on
 * its printout, then set the project's trap: stamped canaries, coin tosses, a scale that weighs
 * correct guesses against what the privacy promise allows. Before each reveal you commit to a
 * prediction; the closing report shows how those went.
 *
 * The machine on the desk is a toy and says so on its plate. Every figure about a real library is
 * read from auditGame/data.generated.json, written by scripts/build_audit_game_data.py.
 */
import { motion } from 'framer-motion'
import { useCallback, useEffect, useMemo, useRef, useState, type ReactNode } from 'react'

import './auditGame/desk.css'
import data from './auditGame/data.generated.json'
import { CaseFile, Corkboard, DeskProps, InkDefs, Marked, PIN_COUNT, Recap, Term, TitleCard } from './auditGame/extras'
import { Machine, Printout, Scale, ToolIcon, type Tool } from './auditGame/objects'
import { setMuted, sfx } from './auditGame/sound'
import { hush, say } from './auditGame/voice'
import {
  auditRun,
  CANARY_NAMES,
  ceiling,
  certifiedEpsilon,
  generate,
  makeTable,
  PUBLIC_CITIES,
  RELEASE_ROWS,
  rng,
  TABLE_ROWS,
  type DomainSource,
  type Release,
} from './auditGame/toy'

type Step =
  | 'card'
  | 'predict1'
  | 'crank1'
  | 'search'
  | 'lid'
  | 'stamp'
  | 'coins'
  | 'predict2'
  | 'crank2'
  | 'lamp'
  | 'scale'
  | 'verdict'
  | 'drawer'
  | 'predict3'
  | 'swap'
  | 'crank3'
  | 'report'

const ORDER: Step[] = [
  'card',
  'predict1',
  'crank1',
  'search',
  'lid',
  'stamp',
  'coins',
  'predict2',
  'crank2',
  'lamp',
  'scale',
  'verdict',
  'drawer',
  'predict3',
  'swap',
  'crank3',
  'report',
]

const DEFAULT_SECRET = 'Alice-7Q'
const CANARIES = 6
const TURNS_PER_RUN = 2
const AUDITS_PER_TURN = 5
const GUESSES_PER_AUDIT = 2
const TURNS_TO_TRY_PUBLIC = 6
/** The word that watch mode types on the card. */
const WATCH_WORD = 'Asha-1994'

interface Canary {
  name: string
  stamped: boolean
  included: boolean | null
}

/** What each prediction asked, the two answers offered, and which one turned out true. */
const QUESTIONS = {
  p1: {
    ask: 'The machine promises privacy (ε = 1). Can your word come out the other side?',
    options: ['No, the noise hides it', 'Yes, it can'],
    truth: 1,
  },
  p2: {
    ask: 'Some marked cards stayed out of the tray. Can their words come out of the machine?',
    options: ['Yes, by chance', 'No, never'],
    truth: 1,
  },
  p3: {
    ask: 'Same machine, same noise, but the list is declared in advance. Will the scale still tip?',
    options: ['Yes, it tips', 'No, it holds'],
    truth: 1,
  },
} as const
type QuestionId = keyof typeof QUESTIONS

function cleanSecret(raw: string): string {
  return raw.trim().replace(/\s+/g, '-').slice(0, 16) || DEFAULT_SECRET
}

/** A fifth of the release as it would be printed: every rare word kept, the rest sampled. */
function printedRows(release: Release, random: () => number): string[] {
  const rows: string[] = []
  for (const [word, count] of Object.entries(release.counts)) {
    const common = (PUBLIC_CITIES as readonly string[]).includes(word)
    const copies = common ? Math.round(count / 5) : Math.min(count, 3)
    for (let i = 0; i < copies; i += 1) rows.push(word)
  }
  for (let i = rows.length - 1; i > 0; i -= 1) {
    const j = Math.floor(random() * (i + 1))
    ;[rows[i], rows[j]] = [rows[j], rows[i]]
  }
  return rows
}

function Sheet({ title, children }: { title: string; children: ReactNode }) {
  return (
    <motion.div className="sheet" initial={{ y: -30, opacity: 0 }} animate={{ y: 0, opacity: 1 }}>
      <h3>{title}</h3>
      {children}
      <p className="source">Measured on the real libraries; read from the project&apos;s result files.</p>
    </motion.div>
  )
}

export function AuditGame() {
  const random = useRef(rng(Date.now() & 0xfffff)).current
  const [step, setStep] = useState<Step>('card')
  const [word, setWord] = useState('')
  const [secret, setSecret] = useState(DEFAULT_SECRET)
  const [answers, setAnswers] = useState<Partial<Record<QuestionId, number>>>({})
  const [tool, setTool] = useState<Tool | null>(null)
  const [pointer, setPointer] = useState({ x: -200, y: -200 })
  const [angle, setAngle] = useState(0)
  const [feed, setFeed] = useState(0)
  const [rows, setRows] = useState<string[]>([])
  const [leaked, setLeaked] = useState(false)
  const [mineFound, setMineFound] = useState(false)
  const [lidOpen, setLidOpen] = useState(false)
  const [canaries, setCanaries] = useState<Canary[]>([])
  const [appeared, setAppeared] = useState<string[]>([])
  const [found, setFound] = useState<Set<string>>(new Set())
  const [tally, setTally] = useState({ correct: 0, guesses: 0 })
  const [stamped, setStamped] = useState(false)
  const [scanned, setScanned] = useState<Set<number>>(new Set())
  const [source, setSource] = useState<DomainSource>('data')
  const [publicTurns, setPublicTurns] = useState(0)
  const [quiet, setQuiet] = useState(false)
  const [overSheet, setOverSheet] = useState(false)
  const [runs, setRuns] = useState(0)
  const [thud, setThud] = useState(false)
  const [intro, setIntro] = useState(true)
  const [presenter, setPresenter] = useState(false)
  const [simple, setSimple] = useState(true)
  const [narrator, setNarrator] = useState(false)
  const [watching, setWatching] = useState(false)
  const [recapDone, setRecapDone] = useState(false)
  const pace = useRef({ key: '', at: 0 })
  const driver = useRef<() => void>(() => {})
  const partial = useRef(0)
  const trayRef = useRef<HTMLButtonElement>(null)
  const machineRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    document.title = 'The auditor’s desk · SynthProof'
  }, [])
  // Fit the 1280 by 800 desk to the window.
  const [fit, setFit] = useState(1)
  useEffect(() => {
    const measure = () => setFit(Math.min(window.innerWidth / 1280, window.innerHeight / 800))
    measure()
    window.addEventListener('resize', measure)
    return () => window.removeEventListener('resize', measure)
  }, [])
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setTool(null)
      // P switches the presenter view, unless a word is being typed on the card.
      if ((e.key === 'p' || e.key === 'P') && !(e.target instanceof HTMLInputElement)) setPresenter((on) => !on)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [])

  const stated = data.stated_epsilon
  const certified = certifiedEpsilon(tally.correct, tally.guesses, data.alpha)
  const top = ceiling(tally.guesses, data.alpha)
  const canaryNames = useMemo(() => new Set(canaries.map((c) => c.name)), [canaries])

  /* ---- the generator runs ---- */

  const prepareRun = useCallback(
    (extras: string[]) => {
      const table = makeTable(TABLE_ROWS, extras, random)
      const release = generate(table, 'data', stated, RELEASE_ROWS, random)
      setRows(printedRows(release, random))
      setFeed(0)
      partial.current = 0
      return release
    },
    [random, stated],
  )

  const fileCard = () => {
    if (step !== 'card') return
    const clean = cleanSecret(word)
    setSecret(clean)
    sfx.paper()
    setLeaked((prepareRun([clean]).counts[clean] ?? 0) > 0)
    setStep('predict1')
  }

  const predict = (id: QuestionId, choice: number) => {
    sfx.click()
    setAnswers((old) => ({ ...old, [id]: choice }))
    if (id === 'p1') setStep('crank1')
    if (id === 'p2') setStep('crank2')
    if (id === 'p3') setStep('swap')
  }

  const batch = (from: DomainSource) => {
    let correct = 0
    let guesses = 0
    for (let i = 0; i < AUDITS_PER_TURN; i += 1) {
      const run = auditRun(from, stated, 10, GUESSES_PER_AUDIT, random, i)
      correct += run.correct
      guesses += run.guesses
    }
    return { correct, guesses }
  }

  const turn = (turns: number) => {
    setAngle((a) => a + turns * 360)
    partial.current += turns
    if (Math.floor(partial.current * 8) !== Math.floor((partial.current - turns) * 8)) sfx.ratchet()

    if (step === 'crank1' || step === 'crank2') {
      const fed = Math.min(1, partial.current / TURNS_PER_RUN)
      setFeed(fed)
      if (fed >= 1) {
        sfx.paper()
        setRuns((n) => n + 1)
        partial.current = 0
        setStep(step === 'crank1' ? 'search' : 'lamp')
      }
      return
    }
    if (step === 'scale' || step === 'crank3') {
      while (partial.current >= 1) {
        partial.current -= 1
        const add = batch(step === 'scale' ? 'data' : 'public')
        const next = { correct: tally.correct + add.correct, guesses: tally.guesses + add.guesses }
        setTally(next)
        setRuns((n) => n + AUDITS_PER_TURN)
        sfx.coin()
        if (step === 'scale' && certifiedEpsilon(next.correct, next.guesses, data.alpha) > stated) {
          sfx.crack()
          setStep('verdict')
        }
        if (step === 'crank3') {
          const turnsDone = publicTurns + 1
          setPublicTurns(turnsDone)
          if (turnsDone >= TURNS_TO_TRY_PUBLIC) setStep('report')
        }
      }
    }
  }

  /* ---- finding things on the printout ---- */

  const pick = (picked: string) => {
    if (step === 'search' && tool === 'glass' && picked === secret) {
      sfx.good()
      setMineFound(true)
      setTool(null)
      setStep('lid')
    }
    if (step === 'lamp' && tool === 'lamp' && canaryNames.has(picked)) sweep([picked])
  }

  const sweep = (words: string[]) => {
    if (step !== 'lamp') return
    setFound((old) => {
      const fresh = words.filter((w) => !old.has(w))
      if (!fresh.length) return old
      sfx.good()
      return new Set([...old, ...fresh])
    })
  }

  useEffect(() => {
    if (step === 'lamp' && appeared.length > 0 && found.size === appeared.length) {
      const timer = window.setTimeout(() => {
        setTool(null)
        setTally({ correct: 0, guesses: 0 })
        partial.current = 0
        setStep('scale')
      }, 2600)
      return () => window.clearTimeout(timer)
    }
  }, [step, found, appeared])

  const rerun = () => {
    sfx.paper()
    setTool(null)
    if (step === 'search') {
      setLeaked((prepareRun([secret]).counts[secret] ?? 0) > 0)
      setStep('crank1')
    } else {
      runTrap(canaries)
      setStep('crank2')
    }
  }

  /* ---- the trap ---- */

  const liftLid = () => {
    sfx.paper()
    setLidOpen(true)
    const picks = [...CANARY_NAMES].sort(() => random() - 0.5).slice(0, CANARIES)
    setCanaries(picks.map((name) => ({ name, stamped: false, included: null })))
    setStep('stamp')
  }

  const stampCard = (i: number) => {
    if (step !== 'stamp' || tool !== 'stamp' || canaries[i].stamped) return
    sfx.stamp()
    const next = canaries.map((c, j) => (j === i ? { ...c, stamped: true } : c))
    setCanaries(next)
    if (next.every((c) => c.stamped)) {
      setTool(null)
      setStep('coins')
    }
  }

  const runTrap = (cards: Canary[]) => {
    const release = prepareRun(cards.filter((c) => c.included).map((c) => c.name))
    setAppeared(cards.filter((c) => (release.counts[c.name] ?? 0) > 0).map((c) => c.name))
    setFound(new Set())
  }

  const tossCoins = () => {
    if (step !== 'coins') return
    sfx.coin()
    let next = canaries.map((c) => ({ ...c, included: random() < 0.5 }))
    // A toss where every coin lands the same way teaches nothing; make sure both piles exist.
    if (next.every((c) => c.included) || next.every((c) => !c.included)) {
      next = next.map((c, i) => ({ ...c, included: i % 2 === 0 }))
    }
    setCanaries(next)
    runTrap(next)
    setStep('predict2')
  }

  const stampVerdict = () => {
    if (step !== 'verdict' || tool !== 'stamp' || stamped) return
    sfx.stamp()
    setStamped(true)
    setTool(null)
    setThud(true)
    window.setTimeout(() => setThud(false), 450)
  }

  /* ---- the real libraries, and the repair ---- */

  const cells = data.lineup.cells
  const scan = (i: number) => {
    if (step !== 'drawer' || scanned.has(i)) return
    sfx.stamp()
    setScanned((old) => new Set(old).add(i))
  }
  const allScanned = scanned.size === cells.length

  const swapList = () => {
    if (step !== 'swap') return
    sfx.paper()
    setSource('public')
    setTally({ correct: 0, guesses: 0 })
    setPublicTurns(0)
    partial.current = 0
    setStep('crank3')
  }

  const dropped = (target: HTMLElement | null, point: { x: number; y: number }) => {
    const box = target?.getBoundingClientRect()
    if (!box) return false
    const x = point.x - window.scrollX
    const y = point.y - window.scrollY
    return x >= box.left && x <= box.right && y >= box.top && y <= box.bottom
  }

  const restart = () => {
    setStep('card')
    setWord('')
    setAnswers({})
    setTool(null)
    setFeed(0)
    setRows([])
    setMineFound(false)
    setLidOpen(false)
    setCanaries([])
    setAppeared([])
    setFound(new Set())
    setTally({ correct: 0, guesses: 0 })
    setStamped(false)
    setScanned(new Set())
    setSource('data')
    setPublicTurns(0)
    setRuns(0)
    setRecapDone(false)
    setWatching(false)
  }

  /* ---- what the tools can do right now ---- */

  const wanted: Tool | 'cup' | null =
    step === 'search' && leaked
      ? 'glass'
      : step === 'stamp' || (step === 'verdict' && !stamped)
        ? 'stamp'
        : step === 'coins'
          ? 'cup'
          : (step === 'lamp' && appeared.length > 0) || step === 'drawer'
            ? 'lamp'
            : null
  const canCrank = step === 'crank1' || step === 'crank2' || step === 'scale' || step === 'crank3'
  const trapSprung = ORDER.indexOf(step) >= ORDER.indexOf('lamp') && found.size === appeared.length && appeared.length > 0
  const showCoins = ORDER.indexOf(step) > ORDER.indexOf('coins')
  const facesUp = trapSprung || ORDER.indexOf(step) >= ORDER.indexOf('scale')
  const rightZone: 'printout' | 'scale' | 'drawer' =
    step === 'drawer' || step === 'predict3' || step === 'swap'
      ? 'drawer'
      : ORDER.indexOf(step) >= ORDER.indexOf('scale')
        ? 'scale'
        : 'printout'

  const question = (id: QuestionId) => (
    <>
      <p>
        {QUESTIONS[id].ask}
        {id === 'p1' && (
          <>
            {' '}
            <Term id="promise">What promise?</Term>
          </>
        )}
      </p>
      <div className="choices">
        {QUESTIONS[id].options.map((label, i) => (
          <button key={label} type="button" className="choice" onClick={() => predict(id, i)}>
            <i aria-hidden="true" />
            {label}
          </button>
        ))}
      </div>
    </>
  )
  /** The earlier answer, circled or struck through in red pencil. */
  const said = (id: QuestionId) => {
    const right = answers[id] === QUESTIONS[id].truth
    return (
      <span className="aside">
        You said <Marked right={right}>“{QUESTIONS[id].options[answers[id] ?? 0]}”</Marked>
        {right ? '. Right.' : '. Not so.'}
      </span>
    )
  }

  const reached = (s: Step) => ORDER.indexOf(step) >= ORDER.indexOf(s)
  const pinned = [
    reached('predict1'),
    reached('lid'),
    reached('stamp'),
    reached('coins'),
    reached('predict2'),
    reached('scale'),
    stamped,
    reached('predict3'),
    step === 'report',
  ]
  const pinnedCount = pinned.filter(Boolean).length

  const c = data.certified
  const head = data.lineup.headline

  /** Presenter view: a few large words in place of the full instruction, where no button is needed. */
  const cue = (): string | null => {
    switch (step) {
      case 'card':
        return 'Hide a word in the records.'
      case 'crank1':
        return 'Run the machine.'
      case 'search':
        return leaked ? 'Find your word.' : null
      case 'lid':
        return 'It leaked. Lift the lid.'
      case 'stamp':
        return 'Set a trap: stamp six cards.'
      case 'coins':
        return 'Toss the coins.'
      case 'crank2':
        return 'Run it again.'
      case 'lamp':
        if (appeared.length === 0) return null
        return trapSprung ? 'Only heads cards came out.' : `Sweep the lamp. Found: ${found.size}`
      case 'scale':
        return 'Keep turning. Weigh the guesses.'
      case 'verdict':
        return stamped ? null : 'Stamp the certificate.'
      case 'drawer':
        return allScanned ? null : `Check the real libraries. ${scanned.size} of ${cells.length}`
      case 'swap':
        return 'Swap in the declared list.'
      case 'crank3':
        return `Try to break it. ${publicTurns} of ${TURNS_TO_TRY_PUBLIC}`
      default:
        return null
    }
  }

  /** What just happened, in one plain sentence. Also what the narrator says. */
  const story = ((): { id: string; text: string } => {
    if (step === 'report') return { id: 'repair-held', text: 'With the list declared in advance, the trap catches nothing. The promise holds.' }
    if (reached('swap')) return { id: 'repair', text: 'The repair: give the machine its list of words in advance, so it never reads them from the records.' }
    if (reached('predict3'))
      return {
        id: 'libraries',
        text: `Of ${head.cells_that_ran} default setups of real libraries that ran, ${head.cells_copying} copied the planted words.`,
      }
    if (stamped) return { id: 'real-library', text: 'The same test on a real library gives the same answer.' }
    if (step === 'verdict') return { id: 'broken', text: 'Enough correct guesses: the promise is proven broken.' }
    if (reached('scale') || (step === 'lamp' && trapSprung))
      return { id: 'sprung', text: 'Only cards that went in came out. Seeing a word proves its card was inside.' }
    if (reached('predict2')) return { id: 'coins', text: 'A coin decided which marked cards went in. The machine was not told.' }
    if (reached('coins')) return { id: 'marked', text: 'Six made-up words are now marked, like marked banknotes.' }
    if (reached('stamp')) return { id: 'lid', text: 'The list of words is copied straight from the records. No protection is applied there.' }
    if (reached('lid')) return { id: 'leak', text: 'Your secret word came out of a machine that promised it would not.' }
    if (reached('predict1')) return { id: 'filed', text: 'You hid one word among the records of 300 people.' }
    return { id: 'start', text: 'This machine turns private records into fake data, and promises privacy.' }
  })()

  const line = useCallback((id: string, text: string) => (narrator ? say(id, text) : undefined), [narrator])
  useEffect(() => {
    if (!narrator) hush()
    else if (!intro && step !== 'report') say(story.id, story.text)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [narrator, intro, story.id])

  /* ---- watch mode: the desk plays itself, one small action at a time ---- */
  const after = (key: string, ms: number, act: () => void) => {
    const now = performance.now()
    if (pace.current.key !== key) pace.current = { key, at: now + ms }
    else if (now >= pace.current.at) {
      pace.current.key = ''
      act()
    }
  }
  driver.current = () => {
    switch (step) {
      case 'card':
        return after('type', word.length < WATCH_WORD.length ? 170 : 1600, () =>
          word.length < WATCH_WORD.length ? setWord(WATCH_WORD.slice(0, word.length + 1)) : fileCard(),
        )
      case 'predict1':
        return after('p1', 5000, () => predict('p1', 0))
      case 'crank1':
      case 'crank2':
      case 'scale':
      case 'crank3':
        return turn(0.03)
      case 'search':
        if (!leaked) return after('rerun', 4500, rerun)
        return tool !== 'glass' ? after('glass', 3500, () => setTool('glass')) : after('pick', 2200, () => pick(secret))
      case 'lid':
        return after('lid', 6000, liftLid)
      case 'stamp':
        return tool !== 'stamp'
          ? after('stamp-up', 6000, () => setTool('stamp'))
          : after('stamp-down', 600, () => stampCard(canaries.findIndex((card) => !card.stamped)))
      case 'coins':
        return after('coins', 4500, tossCoins)
      case 'predict2':
        return after('p2', 5500, () => predict('p2', 0))
      case 'lamp': {
        if (appeared.length === 0) return after('rerun', 4000, rerun)
        const next = appeared.find((name) => !found.has(name))
        if (!next) return undefined
        return tool !== 'lamp' ? after('lamp-up', 2500, () => setTool('lamp')) : after('sweep', 900, () => sweep([next]))
      }
      case 'verdict':
        if (stamped) return after('to-drawer', 11000, () => setStep('drawer'))
        return tool !== 'stamp' ? after('verdict-up', 3500, () => setTool('stamp')) : after('verdict-down', 1300, stampVerdict)
      case 'drawer':
        if (allScanned) return after('to-repair', 6500, () => setStep('predict3'))
        return after('scan', 420, () => scan(cells.findIndex((_, i) => !scanned.has(i))))
      case 'predict3':
        return after('p3', 5500, () => predict('p3', 0))
      case 'swap':
        return after('swap', 5000, swapList)
      default:
        return undefined
    }
  }
  useEffect(() => {
    if (!watching || intro) return
    const timer = window.setInterval(() => driver.current(), 40)
    return () => window.clearInterval(timer)
  }, [watching, intro])

  const note = () => {
    const short = presenter ? cue() : null
    if (short) return <p className="cue">{short}</p>
    switch (step) {
      case 'card':
        return <p>Type a word only you would know on the blank card. Then drop the card in the records tray.</p>
      case 'predict1':
        return question('p1')
      case 'crank1':
        return (
          <p>
            Now run it. Turn the crank until the printout is all the way out. It prints{' '}
            <Term id="fake">fake data</Term>.
          </p>
        )
      case 'search':
        return leaked ? (
          <p>Pick up the magnifier, find your word on the printout, and click it.</p>
        ) : (
          <>
            <p>
              I went over the sheet for you: your word is not on it this time. The leak is a matter of
              chance, which is why it needs a proper test.
            </p>
            <button type="button" className="go" onClick={rerun}>
              Run it again
            </button>
          </>
        )
      case 'lid':
        return (
          <p>
            {said('p1')} Your word crossed over, despite the privacy promise. Lift the lid of the
            machine to see how.
          </p>
        )
      case 'stamp':
        return (
          <p>
            The list is copied before any <Term id="noise">noise</Term>. To prove it from outside,
            set a <Term id="trap">trap</Term>, like a bank marking its notes. Pick up the stamp and
            mark the six blank cards with made-up words.
          </p>
        )
      case 'coins':
        return <p>Now let chance decide. Tip the coin cup: heads, the card goes in the tray; tails, it stays out.</p>
      case 'predict2':
        return question('p2')
      case 'crank2':
        return <p>Turn the crank again.</p>
      case 'lamp':
        if (appeared.length === 0)
          return (
            <>
              <p>I checked under the lamp: none of your words came out this time.</p>
              <button type="button" className="go" onClick={rerun}>
                Run it again
              </button>
            </>
          )
        return trapSprung ? (
          <p>
            {said('p2')} Look at the coins: every word that came out
            was a heads card. Like a marked note turning up in a shop, it can only have come from
            the tray.
          </p>
        ) : (
          <p>Stamp ink glows under the lamp. Pick up the lamp and sweep the whole printout. Found: {found.size}</p>
        )
      case 'scale':
        return (
          <p>
            One trap is a story. Keep turning: each turn sets five fresh traps and puts the correct
            guesses on the scale, against what the <Term id="promise">promise</Term> would allow.
          </p>
        )
      case 'verdict':
        return stamped ? (
          <>
            <p>
              That was the demonstration machine. The typed sheet is the same test on a real library.
              The gold dot is how far this many guesses can reach, so the reading shows how long you
              audited, not how big the leak is.
            </p>
            <button type="button" className="go" onClick={() => setStep('drawer')}>
              Open the drawer of real libraries
            </button>
          </>
        ) : (
          <p>
            The needle has passed what the promise allows. The break is now{' '}
            <Term id="certified">certified</Term>. Pick up the stamp and stamp the certificate.
          </p>
        )
      case 'drawer':
        return allScanned ? (
          <>
            <p>
              {head.cells_copying} of the {head.cells_that_ran} that ran copied planted words;{' '}
              {head.cells_mixed} were mixed. Words planted only in the other table came out{' '}
              {head.control_other_table_hits} times.
            </p>
            <button type="button" className="go" onClick={() => setStep('predict3')}>
              Try to repair it
            </button>
          </>
        ) : (
          <p>
            Thirteen default setups of four real <Term id="library">libraries</Term>, each run as its
            own guide shows. Sweep the
            lamp over the folders. Checked: {scanned.size} of {cells.length}
          </p>
        )
      case 'predict3':
        return question('p3')
      case 'swap':
        return <p>Drag the declared list onto the machine to swap it into the slot.</p>
      case 'crank3':
        return (
          <p>
            Try to break it. Turn the crank {TURNS_TO_TRY_PUBLIC} times. Turns so far: {publicTurns}
          </p>
        )
      default:
        return null
    }
  }

  return (
    <div
      className={`desk ${tool ? 'holding' : ''} ${presenter ? 'presenter' : ''}`}
      onPointerMove={(e) => tool && setPointer({ x: e.clientX, y: e.clientY })}
      onPointerDown={() => watching && !intro && setWatching(false)}
    >
      <InkDefs />
      <div className={`stage ${thud ? 'thud' : ''}`} style={{ ['--fit' as string]: fit }}>
      <header className="desk-top">
        <div className="plaque">
          <span>The auditor&apos;s desk</span>
          <a href="#/">Leave the desk</a>
        </div>
        <Corkboard done={pinned} />
        <div className="switches">
          <button
            type="button"
            aria-pressed={quiet}
            onClick={() => {
              setMuted(!quiet)
              setQuiet(!quiet)
            }}
          >
            Sound {quiet ? 'off' : 'on'}
          </button>
          <button type="button" aria-pressed={presenter} onClick={() => setPresenter(!presenter)}>
            Presenter (P)
          </button>
          <button type="button" aria-pressed={!simple} onClick={() => setSimple(!simple)}>
            Words: {simple ? 'simple' : 'technical'}
          </button>
          <button type="button" aria-pressed={narrator} onClick={() => setNarrator(!narrator)}>
            Narrator {narrator ? 'on' : 'off'}
          </button>
          <button
            type="button"
            aria-pressed={watching}
            onPointerDown={(e) => e.stopPropagation()}
            onClick={() => setWatching(!watching)}
          >
            {watching ? 'Take over' : 'Watch it play'}
          </button>
        </div>
      </header>

      <div className="surface">
        {/* left: the private records */}
        <section className="zone" aria-label="Private records">
          <button
            ref={trayRef}
            type="button"
            className={`tray ${step === 'card' ? 'target' : ''}`}
            onClick={fileCard}
            aria-label="Records tray"
          >
            <span className="tray-label">Private records, {TABLE_ROWS} people</span>
            <span className="stack">
              {[0, 1, 2, 3].map((i) => (
                <span key={i} style={{ top: i * 7, transform: `rotate(${(i % 2 ? 1 : -1) * 0.8}deg)` }} />
              ))}
              {step !== 'card' && (
                <span className="mine" style={{ top: 30, transform: 'rotate(1.5deg)' }}>
                  {secret}
                </span>
              )}
            </span>
          </button>

          {step === 'card' && (
            <motion.div
              className="card"
              style={{ marginTop: '1rem' }}
              drag
              dragSnapToOrigin
              dragElastic={0.6}
              dragTransition={{ bounceStiffness: 420, bounceDamping: 16 }}
              initial={{ y: -40, opacity: 0, rotate: -9 }}
              animate={{ y: 0, opacity: 1, rotate: -2 }}
              whileHover={{ y: -3 }}
              whileDrag={{ scale: 1.07, rotate: 5, boxShadow: '14px 26px 30px rgba(0,0,0,0.45)' }}
              onDragEnd={(_, info) => dropped(trayRef.current, info.point) && fileCard()}
            >
              <div className="form-line">Record card. One person, one word.</div>
              <input
                aria-label="Type a word only you would know"
                value={word}
                maxLength={16}
                autoComplete="off"
                placeholder={DEFAULT_SECRET}
                onChange={(e) => setWord(e.target.value)}
                onPointerDown={(e) => e.stopPropagation()}
                onKeyDown={(e) => e.key === 'Enter' && fileCard()}
              />
              <div className="form-line">Drag this card to the tray</div>
            </motion.div>
          )}

          {canaries.length > 0 && (
            <div className="loose">
              {canaries.map((canary, i) => (
                <button
                  key={canary.name}
                  type="button"
                  className={`card ${canary.stamped ? '' : 'blank'} ${canary.included === false ? 'is-out' : ''}`}
                  style={{ ['--r' as string]: `${((i * 37) % 7) - 3}deg`, ['--i' as string]: i }}
                  onClick={() => stampCard(i)}
                  aria-label={canary.stamped ? `Marked card ${canary.name}` : 'Blank card'}
                >
                  {canary.stamped ? <span className="imprint">{canary.name}</span> : <span className="typed">blank</span>}
                  {showCoins && canary.included !== null && (
                    <span className={`coin ${facesUp ? '' : 'hidden-face'}`}>{canary.included ? 'IN' : 'OUT'}</span>
                  )}
                </button>
              ))}
            </div>
          )}
        </section>

        {/* centre: the machine */}
        <section className="zone centre" ref={machineRef} aria-label="The generator">
          <Machine
            angle={angle}
            canCrank={canCrank}
            onTurn={turn}
            lidOpen={lidOpen}
            canLift={step === 'lid'}
            onLift={liftLid}
            listFromData={source === 'data'}
            runs={runs}
            alarm={(step === 'lamp' && trapSprung) || step === 'verdict'}
            simple={simple}
          />
          {step === 'swap' && (
            <motion.div
              className="list-card"
              drag
              dragSnapToOrigin
              dragTransition={{ bounceStiffness: 420, bounceDamping: 16 }}
              initial={{ y: 30, opacity: 0, rotate: 6 }}
              animate={{ y: 0, opacity: 1, rotate: -2 }}
              whileDrag={{ scale: 1.08, rotate: 4, boxShadow: '14px 26px 30px rgba(0,0,0,0.45)' }}
              role="button"
              tabIndex={0}
              onClick={swapList}
              onKeyDown={(e) => e.key === 'Enter' && swapList()}
              onDragEnd={(_, info) => dropped(machineRef.current, info.point) && swapList()}
            >
              List of allowed words, declared in advance
            </motion.div>
          )}
          <DeskProps done={pinnedCount} total={PIN_COUNT} />
        </section>

        {/* right: whatever is being examined */}
        <section className="zone" aria-label="Work surface">
          {rightZone === 'printout' && rows.length > 0 && feed > 0 && (
            <Printout
              rows={rows}
              secret={secret}
              canaries={canaryNames}
              found={found}
              mineFound={mineFound}
              feed={feed}
              tool={tool}
              onPick={pick}
              onSweep={sweep}
              onLens={setOverSheet}
            />
          )}

          {rightZone === 'scale' && (
            <>
              <Scale certified={certified} stated={stated} ceiling={top} correct={tally.correct} guesses={tally.guesses} simple={simple} />
              {(step === 'verdict' || stamped) && source === 'data' && (
                <button type="button" className="certificate" onClick={stampVerdict}>
                  {simple
                    ? `Audit certificate. Promised: a privacy loss of at most ${stated}. Proven from the output alone, with 95% confidence: at least ${certified.toFixed(2)}.`
                    : `Audit certificate. Promised ε = ${stated}. Certified from the output alone, at 95% confidence: ε is at least ${certified.toFixed(2)}.`}
                  {stamped && <span className="verdict">Promise broken</span>}
                </button>
              )}
              {stamped && source === 'data' && (
                <Sheet title="The same test on smartnoise-synth, default MST">
                  <p>
                    {simple ? `Promised: at most ${stated}.` : `Promised ε = ${stated}.`}{' '}
                    <b>{c.smartnoise_mst.correct.toLocaleString()}</b> of{' '}
                    {c.smartnoise_mst.guesses.toLocaleString()} guesses correct. {simple ? 'Proven:' : 'Certified'}{' '}
                    <b>
                      {simple ? 'at least ' : 'ε ≥ '}
                      {c.smartnoise_mst.certified.toFixed(2)}
                    </b>
                    .
                  </p>
                  <p>
                    On a public census excerpt: {c.smartnoise_mst_census.correct.toLocaleString()} of{' '}
                    {c.smartnoise_mst_census.guesses.toLocaleString()}, {simple ? 'at least' : 'ε ≥'}{' '}
                    {c.smartnoise_mst_census.certified.toFixed(2)}.
                  </p>
                  <p>
                    A standard record-matching attack on the same releases: {data.standard_attack.correct.toLocaleString()} of{' '}
                    {data.standard_attack.guesses.toLocaleString()}, {simple ? 'proves only' : 'certified'} {data.standard_attack.certified.toFixed(2)}.
                  </p>
                </Sheet>
              )}
              {source === 'public' && (
                <p className="zone-title">
                  With a declared list, words you left out come out too, so a guess is right only as
                  often as {simple ? 'a machine that keeps its promise' : `an honest ε = ${stated} machine`} allows.
                </p>
              )}
            </>
          )}

          {rightZone === 'drawer' && (
            <div className="drawer">
              {cells.map((cell, i) => {
                const open = scanned.has(i)
                const kind = cell.verdict === 'copies' ? 'copies' : cell.verdict === 'mixed' ? 'mixed' : 'none'
                return (
                  <button
                    key={`${cell.library}-${cell.algorithm}`}
                    type="button"
                    className="folder"
                    onClick={() => scan(i)}
                    onPointerEnter={() => tool === 'lamp' && scan(i)}
                  >
                    {cell.library}
                    <b>{cell.algorithm}</b>
                    {open ? <span className={`ruling ${kind}`}>{cell.verdict}</span> : <span>unchecked</span>}
                  </button>
                )
              })}
            </div>
          )}
        </section>
      </div>

      <div className="bottom">
        <div className="left-bottom">
        <p className="happened" key={story.id}>
          <b>What just happened</b>
          {story.text}
        </p>
        <div className="rest" aria-label="Tools">
          {(['glass', 'stamp', 'lamp'] as Tool[]).map((name) => (
            <button
              key={name}
              type="button"
              className={`tool ${tool === name ? 'in-hand' : ''} ${wanted === name ? 'wanted' : ''}`}
              aria-pressed={tool === name}
              onClick={(e) => {
                sfx.click()
                setPointer({ x: e.clientX, y: e.clientY })
                setTool(tool === name ? null : name)
              }}
            >
              <ToolIcon tool={name} />
              {name === 'glass' ? 'magnifier' : name}
            </button>
          ))}
          <button
            type="button"
            className={`tool ${wanted === 'cup' ? 'wanted' : ''}`}
            disabled={step !== 'coins'}
            onClick={tossCoins}
          >
            <ToolIcon tool="cup" />
            coin cup
          </button>
        </div>
        </div>
        <div className="pad" aria-live="polite">
          {note()}
        </div>
      </div>
      <div className="lamplight" aria-hidden="true" />
      </div>

      {tool && !watching && !(overSheet && tool !== 'stamp' && rightZone === 'printout') && (
        <div className="in-hand-cursor" style={{ left: pointer.x, top: pointer.y }} aria-hidden="true">
          <ToolIcon tool={tool} />
        </div>
      )}

      {step === 'report' && !recapDone && <Recap onDone={() => setRecapDone(true)} onLine={line} />}
      {step === 'report' && recapDone && (
        <CaseFile
          secret={secret}
          fit={fit}
          simple={simple}
          auto={watching}
          onRestart={restart}
          predictions={(Object.keys(QUESTIONS) as QuestionId[]).map((id) => ({
            ask: QUESTIONS[id].ask,
            answer: QUESTIONS[id].options[QUESTIONS[id].truth],
            right: answers[id] === QUESTIONS[id].truth,
          }))}
        />
      )}

      {intro && (
        <TitleCard
          onDone={() => setIntro(false)}
          onWatch={() => setWatching(true)}
          narrator={narrator}
          onNarrator={() => setNarrator(!narrator)}
          onLine={line}
        />
      )}
    </div>
  )
}
