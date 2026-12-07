/**
 * The front door. Four ways in, for four kinds of visitor:
 *   Catch Alice      -- anyone, three minutes: break a DP release yourself.
 *   Build a release  -- the curious: choose what to publish and watch what leaks.
 *   Expert console   -- examiners: the full instrument.
 *   Audit a release  -- anyone holding someone else's release: check its channels.
 */
const DOORS = [
  {
    href: '#/alice',
    eyebrow: 'DOOR 1 · 3 MINUTES',
    title: 'Catch Alice',
    body: 'A private release promises nobody can tell whether Alice is in the data. Try to tell anyway. The table holds; what is published around it does not.',
    cta: 'Play the attacker',
    accent: 'border-seal/50 hover:border-seal',
    tag: 'text-seal',
  },
  {
    href: '#/build',
    eyebrow: 'DOOR 2 · HANDS ON',
    title: 'Build a release',
    body: 'Choose what goes into a release: the table, its size, its bounds, the seed, the scores. Each switch shows what it costs in privacy, measured.',
    cta: 'Open the builder',
    accent: 'border-brass/50 hover:border-brass',
    tag: 'text-brass',
  },
  {
    href: '#/console',
    eyebrow: 'DOOR 3 · FULL DEPTH',
    title: 'Expert console',
    body: 'Run real releases, audit them, sign them, and attack the ledger. Every number on screen is computed, and every one links to its source.',
    cta: 'Enter the console',
    accent: 'border-verify/50 hover:border-verify',
    tag: 'text-verify',
  },
  {
    href: '#/audit',
    eyebrow: 'DOOR 4 · BRING YOUR OWN',
    title: 'Audit a release',
    body: 'Got a synthetic release someone else made? Drop in its CSV, its data sheet and, if you hold it, the source table, and see which channels give people away.',
    cta: 'Audit a release',
    accent: 'border-ink/30 hover:border-ink',
    tag: 'text-muted',
  },
]

export function Landing() {
  return (
    <main className="min-h-screen bg-paper text-ink">
      <div className="mx-auto flex max-w-5xl flex-col px-4 py-12 sm:px-6 sm:py-20">
        <p className="font-mono text-[11px] uppercase tracking-[0.18em] text-faint">
          SynthProof · differentially private synthetic data, with its proof
        </p>
        <h1 className="mt-4 font-display text-4xl leading-tight sm:text-6xl">
          Epsilon covers the table.
          <br />
          <span className="text-brass">Not the release.</span>
        </h1>
        <p className="mt-5 max-w-2xl font-sans text-base leading-relaxed text-muted sm:text-lg">
          A differentially private release publishes more than its synthetic table: a row count,
          column bounds, a seed, accuracy scores. We audited each of those channels on its own,
          and built a checker that catches the ones that leak.
        </p>

        <nav aria-label="Ways in" className="mt-12 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {DOORS.map((d) => (
            <a
              key={d.href}
              href={d.href}
              className={`group flex flex-col rounded-2xl border bg-card p-6 shadow-e0 transition ${d.accent} focus:outline-none focus-visible:ring-2 focus-visible:ring-brass`}
            >
              <span className={`font-mono text-[10px] uppercase tracking-[0.16em] ${d.tag}`}>
                {d.eyebrow}
              </span>
              <span className="mt-3 font-display text-2xl">{d.title}</span>
              <span className="mt-3 flex-1 font-sans text-sm leading-relaxed text-muted">
                {d.body}
              </span>
              <span className="mt-6 font-sans text-sm font-semibold text-ink">
                {d.cta} <span className="inline-block transition group-hover:translate-x-1">→</span>
              </span>
            </a>
          ))}
        </nav>

        <nav aria-label="Evidence" className="mt-8">
          <a
            href="#/real-releases"
            className="group inline-flex rounded font-sans text-sm font-semibold text-ink underline decoration-seal/50 underline-offset-4 hover:decoration-seal focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          >
            The same channels in releases made by others →
          </a>
        </nav>

        <nav aria-label="Explainer" className="mt-4">
          <a
            href="#/play"
            className="group inline-flex rounded font-sans text-sm font-semibold text-ink underline decoration-brass/50 underline-offset-4 hover:decoration-brass focus:outline-none focus-visible:ring-2 focus-visible:ring-brass"
          >
            Play the audit: the whole project as a five-level game →
          </a>
        </nav>

        <p className="mt-12 font-sans text-xs text-faint">
          B.Tech capstone · runs locally · every number computed, none typed in.
        </p>
      </div>
    </main>
  )
}
