/* The console's two vocabularies. Expert wording is the default and is what every existing test
 * and e2e spec reads; plain wording is opt-in from the header toggle (PlainEnglish.tsx).
 *
 * Rules for the plain column, which follow the project's standing rules:
 *   - never call a release "safe" or say a leak is absent: the audit says what it could
 *     certify, not that nothing leaked
 *   - no number is ever written here; values are passed in by the caller from the API
 *   - an abbreviation is spelled out, not dropped, so a reader can still search for it
 */

export interface Term {
  expert: string
  plain: string
}

export const TERMS = {
  // ------------------------------------------------------------------ header and shell
  'header.allDoors': { expert: '← all doors', plain: '← all doors' },
  'header.plainToggle': { expert: 'Plain English', plain: 'Plain English' },
  'header.plainToggleTitle': {
    expert: 'Switch labels to plain language',
    plain: 'Switch labels back to the expert wording',
  },
  'console.telemetry': {
    expert: 'Live Instrument Telemetry · Click any dial for mechanism KaTeX math',
    plain: 'The headline numbers · Click any card for what it means and the maths behind it',
  },
  'console.compactProved': { expert: 'ε Proved', plain: 'Privacy promised' },
  'console.compactAudited': { expert: 'ε Audited', plain: 'Leak our test measured' },
  'console.compactReach': { expert: 'Audit Reach', plain: 'Most this test could catch' },
  'console.compactCorr': { expert: 'Correlation MAE', plain: 'Pattern drift' },
  'console.compactLedger': { expert: 'Ledger', plain: 'Logbook' },
  'console.chainIntact': { expert: '✓ Chain Intact', plain: '✓ Logbook: no changes found' },
  'console.chainBroken': { expert: '✗ Chain Compromised', plain: '✗ Logbook: tampering detected' },
  'sheet.title': { expert: 'Privacy Data Sheet', plain: 'Privacy Data Sheet' },
  'sheet.blurb': {
    expert: 'Cryptographic machine-checkable proof bundle emitted with this release.',
    plain:
      'The signed record that ships with this release: what was promised, what was measured, and how anyone can check it.',
  },

  // ------------------------------------------------------------------ KPI cards
  'kpi.proved.key': { expert: 'PRIVACY · PROVED', plain: 'Privacy promised' },
  'kpi.proved.lay': {
    expert: 'Privacy budget charged to this release',
    plain: 'How much privacy this release was allowed to spend (smaller is stricter)',
  },
  'kpi.audited.key': { expert: 'PRIVACY · AUDITED', plain: 'Leak our test measured' },
  'kpi.audited.lay': {
    expert: 'What an attacker simulation detected',
    plain: 'How much leakage a simulated attacker could demonstrate',
  },
  'kpi.ceiling.key': { expert: 'AUDIT · CEILING', plain: 'Most this test could catch' },
  'kpi.ceiling.lay': {
    expert: 'The most this audit could have caught',
    plain: 'The largest leak this test is able to measure at all',
  },
  'kpi.ceiling.inRange': { expert: 'IN RANGE', plain: 'Test can check this' },
  'kpi.ceiling.overReach': { expert: 'OVER REACH', plain: 'Beyond what the test can check' },
  'kpi.fidelity.key': { expert: 'UTILITY · FIDELITY', plain: 'How faithful' },
  'kpi.fidelity.lay': {
    expert: 'Pairwise correlation shift from real data',
    plain: 'How far the patterns between columns moved from the real data (0 is identical)',
  },
  'kpi.size.key': { expert: 'RELEASE · SIZE', plain: 'Rows released' },
  'kpi.size.lay': {
    expert: 'Records in the released synthetic table',
    plain: 'Made-up (synthetic) records in the published table',
  },
  'kpi.ledger.key': { expert: 'LEDGER · HEIGHT', plain: 'Logbook entries' },
  'kpi.ledger.lay': {
    expert: 'Entries committed in the hash chain',
    plain: 'Releases recorded in the tamper-evident logbook',
  },
  'kpi.seal.key': { expert: 'INTEGRITY · SEAL', plain: 'Logbook check' },
  'kpi.seal.lay': {
    expert: 'Is the cryptographic chain intact now?',
    plain: 'Has anyone altered the logbook since it was written?',
  },
  'kpi.seal.verified': { expert: 'VERIFIED', plain: 'No changes found' },
  'kpi.seal.cracked': { expert: 'CRACKED', plain: 'Changes found' },

  // ------------------------------------------------------------------ right rail
  'gauge.eyebrow': { expert: 'PRESSURE GAUGE', plain: 'BUDGET USED' },
  'gauge.title': { expert: 'ε Budget', plain: 'Privacy budget spent so far' },
  'range.eyebrow': { expert: 'AUDIT RANGE', plain: 'TEST RANGE' },
  'range.title': { expert: 'Detection Reach (MIQE)', plain: 'What this test can measure' },
  'range.ceilingAxis': { expert: 'Audit ceiling', plain: 'Most this test could catch' },
  'range.idle': {
    expert: 'Run a release to compute the empirical detection frontier.',
    plain: 'Run a release to see what this test can measure.',
  },
  'marginals.eyebrow': { expert: 'STATISTICAL FIDELITY', plain: 'HOW FAITHFUL' },
  'marginals.title': { expert: 'Marginal Distributions', plain: 'Column by column' },
  'marginals.blurb': {
    expert: 'Real (outline) vs Synthetic (brass)',
    plain: 'Real data (outline) vs made-up data (brass)',
  },
  'log.eyebrow': { expert: 'AUDIT TIMELINE', plain: 'WHAT HAPPENED' },
  'log.title': { expert: 'Streamed Execution', plain: 'Step by step, as it runs' },

  // ------------------------------------------------------------------ channels
  'channels.eyebrow': { expert: 'CHANNELS', plain: 'EXTRA DETAILS' },
  'channels.title': {
    expert: 'What ε does not cover',
    plain: 'What the privacy promise does not cover',
  },
  'channels.allInside': { expert: 'all inside ε', plain: 'all covered by the promise' },
  'channels.notAudited': { expert: 'not audited', plain: 'not tested' },
  'channels.measuredTitle': {
    expert: 'audited ε measured for this kind of channel: naive | mitigated',
    plain: 'leak measured for this kind of detail in our tests: as published | after the fix',
  },
  'channels.verdict.leak': {
    expert: 'leak',
    plain: 'Leaks: published outside the privacy promise',
  },
  'channels.verdict.unverifiable': {
    expert: 'unverifiable',
    plain: 'Cannot be checked from the release alone',
  },
  'channels.verdict.outside': {
    expert: 'outside ε',
    plain: 'Not covered, and the sheet says so itself',
  },
  'channels.verdict.inside': { expert: 'inside', plain: 'Covered by the privacy promise' },
  'channels.verdict.withheld': { expert: 'withheld', plain: 'Not published' },

  // ------------------------------------------------------------------ ledger
  'ledger.title': { expert: 'The Ledger', plain: 'The Logbook' },
  'ledger.chip': { expert: 'TAMPER-EVIDENT CHAIN', plain: 'TAMPER-EVIDENT' },
  'ledger.blurb': {
    expert:
      'Every release charged, SHA-256 hash-chained, and Ed25519-signed. Tamper-evident spine with live attack simulation.',
    plain:
      'Every release is recorded, linked to the one before it by a fingerprint, and signed, so a later edit shows. Try tampering with it below.',
  },
  'ledger.notChecked': { expert: 'not checked', plain: 'not checked' },
  'ledger.verified': {
    expert: 'chain integrity: verified',
    plain: 'logbook check: no changes found',
  },
  'ledger.broken': {
    expert: 'attack detected: chain broken',
    plain: 'tampering detected: logbook broken',
  },
  'ledger.simulator': { expert: 'Adversarial Attack Simulator:', plain: 'Try to tamper with it:' },
  'ledger.reset': { expert: 'Reset Chain', plain: 'Reset logbook' },
  'ledger.intercepted': {
    expert: '🚨 Cryptographic Attack Intercepted',
    plain: '🚨 Tampering caught',
  },
  'attack.modify_eps.label': {
    expert: 'Retroactive Spend Manipulation',
    plain: 'Rewrite a past privacy charge',
  },
  'attack.modify_eps.blurb': {
    expert: 'Rewrites historical epsilon budget directly in SQLite, breaking the row hash.',
    plain:
      "Edits an old entry's privacy charge straight in the database, so that entry's fingerprint no longer matches.",
  },
  'attack.truncate.label': {
    expert: 'History Truncation Attack',
    plain: 'Delete the latest entries',
  },
  'attack.truncate.blurb': {
    expert: 'Deletes recent spend blocks; caught by the signed checkpoint ledger_head.',
    plain:
      'Removes the newest entries; caught because the signed note of where the logbook ended no longer matches.',
  },
  'attack.corrupt_hash.label': {
    expert: 'Merkle Hash Corruption',
    plain: "Corrupt the chain's fingerprint",
  },
  'attack.corrupt_hash.blurb': {
    expert: 'Injects fraudulent row hashes, breaking parent SHA-256 chain links.',
    plain: 'Swaps in fake fingerprints, so the link to the entry before breaks.',
  },
  'attack.corrupt_signature.label': {
    expert: 'Signature Forgery Attack',
    plain: 'Forge a signature',
  },
  'attack.corrupt_signature.blurb': {
    expert: 'Corrupts Ed25519 signature bytes to simulate unauthenticated entries.',
    plain: 'Damages a digital signature, so the entry no longer proves who wrote it.',
  },

  // ------------------------------------------------------------------ frontier
  'frontier.title': {
    expert: 'Measured Frontier & Correlation Topology',
    plain: 'Privacy against usefulness, as measured',
  },
  'frontier.panel': { expert: 'Privacy-utility frontier', plain: 'Privacy against usefulness' },
  'frontier.axis': {
    expert: 'TSTR F1 vs proved ε',
    plain: 'accuracy of a model trained on the synthetic data, against the privacy promised',
  },
  'frontier.colTstr': { expert: 'TSTR F1', plain: 'accuracy (trained on synthetic)' },
  'frontier.colProved': { expert: 'proved ε', plain: 'privacy promised' },
  'frontier.colTarget': { expert: 'target ε', plain: 'privacy asked for' },
  'frontier.colCorr': { expert: 'corr. error', plain: 'pattern drift' },
  'frontier.colEntry': { expert: 'ledger entry', plain: 'logbook entry' },

  // ------------------------------------------------------------------ pipeline stages
  'stage.split': { expert: 'Split fit / holdout', plain: 'Set aside data for checking' },
  'stage.budget': { expert: 'Allocate budget', plain: 'Divide the privacy budget' },
  'stage.canaries': { expert: 'Plant canaries', plain: 'Plant test records' },
  'stage.profile': { expert: 'DP domain profile', plain: 'Measure column ranges, privately' },
  'stage.fit': { expert: 'Fit mechanism', plain: 'Learn noisy summaries' },
  'stage.generate': { expert: 'Sample synthetic', plain: 'Generate made-up records' },
  'stage.audit': { expert: 'Canary audit', plain: 'Look for the planted records' },
  'stage.utility_fit': {
    expert: 'Re-fit without canaries',
    plain: 'Learn again without the test records',
  },
  'stage.utility': { expert: 'Downstream utility', plain: 'How useful is the result' },
  'stage.attack': {
    expert: 'Membership inference',
    plain: 'Membership inference attack (MIA): was this person in the data?',
  },
  'stage.attack_domias': {
    expert: 'Density-ratio attack (DOMIAS)',
    plain: 'Density-ratio membership attack (DOMIAS)',
  },
  'stage.attack_singling_out': {
    expert: 'Singling out (exact match)',
    plain: 'Can one person be picked out?',
  },
  'stage.attack_linkability': {
    expert: 'Linkability',
    plain: 'Can records be linked to a person?',
  },
  'stage.attack_attribute_inference': {
    expert: 'Attribute inference',
    plain: 'Can a hidden value be guessed?',
  },

  // ------------------------------------------------------------------ chamber
  'chamber.real': { expert: 'Real Sensitive Data', plain: 'Real records' },
  'chamber.realDesc': {
    expert: 'Original sensitive training distribution (Blue)',
    plain: 'The private data the release was learned from (Blue)',
  },
  'chamber.synth': { expert: 'DP Synthetic Cloud', plain: 'Made-up records' },
  'chamber.synthDesc': {
    expert: 'Generative release with provable (ε, δ) bounds (Yellow)',
    plain: 'What is published, generated under the privacy promise (Yellow)',
  },
  'chamber.canaries': { expert: 'Adversarial Canaries', plain: 'Planted test records' },
  'chamber.canariesDesc': {
    expert: 'Extreme outlier decoys for empirical audit',
    plain: 'Unusual fake records planted to test for leaks',
  },
  'chamber.renderCanaries': { expert: 'Render Canary Probes', plain: 'Show test records' },
  'chamber.affinityRays': { expert: 'Affinity Rays', plain: 'Nearest-match lines' },
  'chamber.legendTitle': { expert: 'Manifold Identification', plain: "What you're looking at" },
  'chamber.badgeReal': { expert: 'SENSITIVE REAL MANIFOLD', plain: 'REAL RECORDS' },
  'chamber.badgeSynth': { expert: 'DP SYNTHETIC CLOUD', plain: 'MADE-UP RECORDS' },
  'chamber.inspect.real.title': {
    expert: 'Sensitive Training Records (Ground Truth)',
    plain: 'Real records',
  },
  'chamber.inspect.real.desc': {
    expert:
      'Original sensitive records from the source training distribution. Under differential privacy, individual record presence is mathematically obscured.',
    plain:
      'The private records the release was learned from. They are never published; the privacy promise limits how much any one of them can change what is.',
  },
  'chamber.inspect.synthetic.title': {
    expert: 'DP Synthetic Cloud (AIM Generative Output)',
    plain: 'Made-up records',
  },
  'chamber.inspect.synthetic.desc': {
    expert:
      'Calibrated synthetic samples generated under strict DP bounds (ε). Aims to keep joint column correlations; the ε guarantee bounds what any one training record can change, it does not promise zero memorisation.',
    plain:
      'Records generated from noisy summaries of the real data. This is what gets published, and what the privacy promise (ε) covers.',
  },
  'chamber.inspect.canary.title': {
    expert: 'Adversarial Canary Decoys (Audit Probes)',
    plain: 'Planted test records',
  },
  'chamber.inspect.canary.desc': {
    expert:
      'High-dimensional outlier decoys planted during generation. The empirical distance to the nearest synthetic sample establishes the verified privacy ceiling.',
    plain:
      'Unusual fake records slipped into the data before generating. If the release copies them, the test notices; how many there are sets the most the test can catch.',
  },

  // ------------------------------------------------------------------ abbreviations
  'abbr.GDP': { expert: 'GDP', plain: 'Gaussian differential privacy (GDP)' },
  'abbr.LiRA': { expert: 'LiRA', plain: 'likelihood-ratio attack (LiRA)' },
  'abbr.MIA': { expert: 'MIA', plain: 'membership inference attack (MIA)' },
  'abbr.TSTR': { expert: 'TSTR', plain: 'trained on synthetic, tested on real (TSTR)' },
  'abbr.TRTR': { expert: 'TRTR', plain: 'trained on real, tested on real (TRTR)' },

  // ------------------------------------------------------------------ upload wizard
  'upload.title': { expert: 'Upload a CSV', plain: 'Upload your own table' },
  'upload.blurb': {
    expert:
      'Declare each column’s public domain, or estimate it under DP and charge it to ε. A domain left inferred is read from the data, and the checker flags it.',
    plain:
      'Say what values each column can hold, or have them estimated privately for part of the budget. If they are read from your file instead, the checker flags it as a leak.',
  },
  'upload.step.file': { expert: 'File', plain: 'Your file' },
  'upload.step.columns': { expert: 'Columns', plain: 'Columns' },
  'upload.step.domain': { expert: 'Domain', plain: 'Possible values' },
  'upload.step.review': { expert: 'Review', plain: 'Check and upload' },
  'upload.steps': { expert: 'Upload steps', plain: 'Upload steps' },
  'upload.drop': {
    expert: 'Drop CSV here or click to browse',
    plain: 'Drop CSV here or click to browse',
  },
  'upload.fileLabel': { expert: 'CSV file', plain: 'Your CSV file' },
  'upload.reading': { expert: 'Reading the file…', plain: 'Reading your file…' },
  'upload.preview': {
    expert: 'Preview only: nothing is registered or stored until you upload.',
    plain: 'Just a look: nothing is kept until you press upload.',
  },
  'upload.sampleCaption': {
    expert: 'First rows of your file, as the server read them',
    plain: 'The first rows of your file',
  },
  'upload.include': { expert: 'Release this column', plain: 'Include this column' },
  'upload.excluded': { expert: 'not released', plain: 'left out' },
  'upload.kind.legend': { expert: 'Column type', plain: 'What kind of values' },
  'upload.kind.numerical': { expert: 'numerical', plain: 'numbers' },
  'upload.kind.categorical': { expert: 'categorical', plain: 'categories' },
  'upload.kind.hint': {
    expert: 'Suggested from the file; check it.',
    plain: 'A guess from your file; check it.',
  },
  'upload.code.legend': { expert: 'Text code', plain: 'What the code means' },
  'upload.code.hint': {
    expert: 'Pick one: a text code is never converted silently.',
    plain: 'Pick one: the code is never changed without asking.',
  },
  'upload.code.categorical': {
    expert: 'keep as categorical',
    plain: 'treat the whole column as categories',
  },
  'upload.mode.legend': { expert: 'Domain source', plain: 'Where the possible values come from' },
  'upload.mode.hint': {
    expert:
      'This is what the release signs as domain_source, and what the checker reads (C3, RB6).',
    plain: 'The signed sheet says which you chose, and the checker reads it.',
  },
  'upload.mode.declare': {
    expert: 'declare or DP-estimate each column',
    plain: 'state them, or estimate them privately',
  },
  'upload.mode.inferred': {
    expert: 'leave inferred: the checker flags this as a leak (RB6)',
    plain: 'read them from the file: the checker flags this as a leak',
  },
  'upload.inferredWarning': {
    expert:
      'Kinds, bounds and category lists will be read from the file with no privacy budget, so a value held by one person can appear in the release. Your column choices are not sent. The checker flags this as a leak (RB6, channel C3).',
    plain:
      'The possible values will be copied from your file with no privacy protection, so a value only one person has can show up in the release. Your column choices are not used. The checker flags this as a leak.',
  },
  'upload.col.legend': { expert: 'Domain', plain: 'Possible values' },
  'upload.declare': { expert: 'declare', plain: 'I state them' },
  'upload.dpEstimate': { expert: 'DP-estimate', plain: 'estimate privately' },
  'upload.lower': { expert: 'Public lower bound', plain: 'Smallest possible value' },
  'upload.upper': { expert: 'Public upper bound', plain: 'Largest possible value' },
  'upload.outerLower': { expert: 'Public outer range: lower', plain: 'Widest range: low end' },
  'upload.outerUpper': { expert: 'Public outer range: upper', plain: 'Widest range: high end' },
  'upload.boundsHint': {
    expert: 'Facts you could publish about the domain, not this file’s minimum and maximum.',
    plain:
      'Something you could say in public about the column, not the smallest and largest values in your file.',
  },
  'upload.outerHint': {
    expert: 'A wide public range. The bounds are estimated inside it under DP and charged to ε.',
    plain:
      'A wide range you could say in public. The real range is found inside it privately, which spends some of the budget.',
  },
  'upload.categories': {
    expert: 'Public categories (comma or new line)',
    plain: 'Possible values (comma or new line)',
  },
  'upload.categoriesHint': {
    expert:
      'Values you could publish. A value in the file that is not listed is never released as itself.',
    plain:
      'Values you could say in public. A value in your file that is not on the list never appears in the release.',
  },
  'upload.dpCategoriesHint': {
    expert:
      'The category list is estimated under DP: a category held by too few records is suppressed.',
    plain: 'The list is estimated privately: a value too few people share is left out.',
  },
  'upload.costTitle': { expert: 'Domain estimation cost', plain: 'What estimating costs' },
  'upload.costEps': { expert: 'ε you plan to release at', plain: 'Privacy budget you plan to use' },
  'upload.costHint': {
    expert:
      'Used only for this estimate; the run sets its own ε, and the guided release prices it again at that ε. The figures come from the API.',
    plain:
      'Only for this estimate; the release sets its own budget, and the guided release checks the cost again there. The figures come from the server.',
  },
  'upload.typedCodes': {
    expert: 'Missing codes (comma-separated)',
    plain: 'Values that mean “no value” (comma-separated)',
  },
  'upload.typedCodesHint': {
    expert: 'Each is declared public as a missing code; rows are kept and a <column>__missing flag is added.',
    plain: 'Rows with these are kept, and a yes/no column marks them.',
  },
  'privacy.costTitle': {
    expert: 'Domain estimation cost at this ε',
    plain: 'What estimating the values costs at this budget',
  },
  'upload.costLoading': { expert: 'asking the accountant…', plain: 'working it out…' },
  'upload.noCost': {
    expert: 'Every domain is declared, so none of ε goes to estimating it.',
    plain: 'You stated every column, so none of the budget is spent finding the values.',
  },
  'upload.signs': {
    expert: 'domain_source this release will sign',
    plain: 'How the signed sheet will say the values were chosen',
  },
  'upload.checkerTitle': {
    expert: 'Checker preview · C3 column bounds',
    plain: 'What the checker says about the possible values',
  },
  'upload.checkerDp': {
    expert:
      'This sketch carries no accounting record, so the checker sees no domain charge and says unverifiable. The real run’s signed sheet carries the charge (stage: domain), and the checker reads it then.',
    plain:
      'Nothing has run yet, so the checker cannot see the cost of the estimate and cannot confirm it. The real release records that cost, and the checker reads it then.',
  },
  'upload.checkerAfter': {
    expert:
      'The checker’s verdict on the release itself comes with its signed sheet, after the run.',
    plain: 'The checker gives its verdict on the release itself after it runs.',
  },
  'upload.rowsNote': {
    expert:
      'Rows with an empty cell are dropped, except where the column’s codes are declared missing.',
    plain: 'Rows with an empty cell are left out, unless that column’s codes mean “no value”.',
  },
  'upload.submit': { expert: 'Upload with this schema', plain: 'Upload' },
  'upload.submitInferred': {
    expert: 'Upload with an inferred schema',
    plain: 'Upload and read the values from the file',
  },
  'upload.uploading': { expert: 'Uploading…', plain: 'Uploading…' },
  'upload.cancel': { expert: 'Cancel', plain: 'Cancel' },
  'upload.back': { expert: '← Back', plain: '← Back' },
  'upload.next': { expert: 'Next →', plain: 'Next →' },
  'upload.fixFirst': {
    expert: 'Fix the marked fields first.',
    plain: 'Fix the marked fields first.',
  },
  'upload.tag.inferred': { expert: 'inferred: leaks (RB6)', plain: 'read from the file: leaks' },
  'upload.tag.declared': { expert: 'declared', plain: 'values stated' },
  'upload.tag.dp': { expert: 'DP-estimated', plain: 'values estimated privately' },
  'upload.own': { expert: 'Upload your own CSV', plain: 'Use your own table' },
  'upload.ownHint': {
    expert: 'Preview it, type each column, then declare or DP-estimate its domain.',
    plain: 'Look at it first, then say what each column can hold.',
  },

  // ------------------------------------------------------------------ real releases (W14e)
  'realReleases.title': {
    expert: 'Real releases, audited',
    plain: 'Real releases, checked against their sources',
  },
  'realReleases.algorithmCaption': {
    expert:
      'Every DP algorithm in the archive. For each: its releases with exactly the private table’s row count, those that reproduce a rare private extreme, and the chance control for that test. Preregistered (W14e).',
    plain:
      'Each privacy-protected method in the archive. For each: how many of its releases had exactly the real table’s number of rows, how many repeated an unusual real value held by very few people, and how often a lookalike test matched one by chance. These were planned before any release was opened.',
  },
  'realReleases.postHoc': {
    expert: 'Post hoc (amendment A1): exploratory, not a tested prediction',
    plain: 'Post hoc, found after looking (amendment A1): exploratory, not a tested prediction',
  },
  'realReleases.chance': { expert: 'chance control', plain: 'matched by chance' },
  'realReleases.col.library': { expert: 'library', plain: 'library' },
  'realReleases.col.algorithm': { expert: 'algorithm', plain: 'method' },
  'realReleases.col.releases': { expert: 'DP releases', plain: 'releases' },
  'realReleases.col.rowCount': { expert: 'exact row count', plain: 'same number of rows' },
  'realReleases.col.rare': {
    expert: 'reproduces a rare private extreme',
    plain: 'repeats a rare real value',
  },
  'realReleases.zeroNote': {
    expert:
      'A zero means this check did not detect the channel in those releases; it does not rule a leak out.',
    plain: 'A zero means this check did not spot it, not that it is not there.',
  },

  // ------------------------------------------------------------------ audit a release (Door 4)
  'audit.intro': {
    expert:
      'Audit a synthetic release someone else made. The data sheet is read by the release-boundary checker and the channel report; with the source table, the release is compared with the private data it came from: exact row count (C2), source extremes reproduced (C3), value sets copied and one-person values released.',
    plain:
      'Check a made-up (synthetic) table someone else published. Its data sheet is read for the details it gives away; if you also hold the real table it was made from, the two are compared for the giveaways we found in real releases: the same number of rows, the same unusual values, and values only one real person has.',
  },
  'audit.field.release': {
    expert: 'The release (CSV, required)',
    plain: 'The release (CSV, required)',
  },
  'audit.field.sheet': {
    expert: 'Its data sheet (JSON, optional)',
    plain: 'Its data sheet (JSON, optional)',
  },
  'audit.field.source': {
    expert: 'The source table (CSV, optional: only if you hold it)',
    plain: 'The source table (CSV, optional: only if you hold it)',
  },
  'audit.field.releaseHint': {
    expert: 'The synthetic table as published.',
    plain: 'The made-up table, as it was published.',
  },
  'audit.field.sheetHint': {
    expert: 'A SynthProof Privacy Data Sheet or a Croissant record carrying one.',
    plain: 'The record that came with it, if it has one.',
  },
  'audit.field.sourceHint': {
    expert: 'The private table the release was made from.',
    plain: 'The real table the release was made from.',
  },
  'audit.memoryNote': {
    expert: 'Read in memory for this check and not kept on the server.',
    plain: 'Read in memory for this check and not kept on the server.',
  },
  'audit.submit': { expert: 'Audit this release', plain: 'Check this release' },
  'audit.busy': { expert: 'Auditing…', plain: 'Checking…' },
  'audit.results': { expert: 'Audit report', plain: 'What the check found' },
  'audit.sheet.title': { expert: 'What its data sheet says', plain: 'What its data sheet says' },
  'audit.sheet.absent': {
    expert: 'No data sheet was given, so no published channel was read from one.',
    plain: 'No data sheet was given, so there was nothing to read from one.',
  },
  'audit.sheet.notRecognised': {
    expert:
      'Not recognised as a SynthProof Privacy Data Sheet or a Croissant record carrying one, so its channels were not read.',
    plain:
      'This file is not a data sheet this check can read, so nothing was read from it. The checks below do not depend on it.',
  },
  'audit.sig.valid-embedded-key': {
    expert:
      'Signature: valid against the public key the sheet itself carries. That shows the sheet was not edited after signing, not who signed it.',
    plain:
      'Signature: it checks out against the key printed in the sheet, so the sheet was not changed after it was signed. It does not show who signed it.',
  },
  // A Croissant record: the embedded sheet's signature verifies, but a field mirrored above it
  // (the epsilon a reader sees first, say) was edited. The signed sheet is intact (F3 review).
  'audit.sig.record-altered': {
    expert:
      'Signature: the embedded sheet is valid against the public key it carries, but the Croissant fields mirrored above it were edited and no longer match it. Trust the signed sheet, not the record.',
    plain:
      'Signature: the signed sheet inside it was not changed, but the summary written above it was, and now says something different. Go by the signed sheet, not the summary.',
  },
  'audit.sig.invalid': {
    expert: 'Signature: INVALID. The sheet was edited after signing, or signed with another key.',
    plain: 'Signature: does not check out. The sheet was changed after it was signed, or the key does not match.',
  },
  'audit.sig.absent': {
    expert: 'Signature: absent. Nothing shows the sheet was not edited.',
    plain: 'Signature: none. Nothing shows the sheet was not changed.',
  },
  'audit.sig.no-embedded-key': {
    expert: 'Signature: present, but the sheet carries no public key to check it against.',
    plain: 'Signature: present, but the sheet has no key to check it with.',
  },
  'audit.source.title': {
    expert: 'Checked against your source table',
    plain: 'Checked against your source table',
  },
  'audit.source.absent': {
    expert:
      'No source table was given, so the release was not compared with the data it was made from.',
    plain: 'You did not add the real table, so the release was not compared with it.',
  },
  'audit.extremes.list': {
    expert: 'Source extremes the release reproduces',
    plain: 'Unusual real values that appear in the release',
  },
  'audit.valueSets.list': { expert: 'Value sets, column by column', plain: 'Column by column' },
  'audit.rare': { expert: 'rare', plain: 'few people' },
  'audit.limits.title': {
    expert: 'What this check cannot tell you',
    plain: 'What this check cannot tell you',
  },
  'audit.limits.chance': {
    expert:
      'No chance control: there is no comparable table to estimate how often a sound release would match a source value by chance. A match is evidence of copying, not proof.',
    plain:
      'There is no lookalike table to show how often a fair release would repeat a real value by luck. A match points at copying; it does not prove it.',
  },
  'audit.limits.range': {
    expert:
      'No public range: every extreme of the source was checked, including natural bounds a sound release reproduces too. Only rare extremes point at someone.',
    plain:
      'Nobody said what range each column can hold, so every smallest and largest value was checked, even natural ones like an age of zero. Only values few people have point at someone.',
  },
  'audit.limits.noSource': {
    expert: 'Without the source table, nothing here measures the release against the people in it.',
    plain: 'Without the real table, nothing here compares the release with the people in it.',
  },
  'audit.findings.title': {
    expert: 'Release-boundary findings (RB0–RB15)',
    plain: 'Everything the release checks found in the sheet',
  },
  'audit.findings.list': {
    expert: 'Every release-boundary finding, in the checker’s order',
    plain: 'Each thing the release checks found',
  },
  'audit.findings.none': {
    expert:
      'The release-boundary checks returned no finding for this sheet. A check that finds nothing has not detected that channel; it does not show the channel is absent.',
    plain:
      'The release checks found nothing to report in this sheet. That means they did not spot anything, not that nothing is there.',
  },
  'audit.findings.details': { expert: 'Finding', plain: 'Details' },
  'audit.findings.consequence': { expert: 'Consequence', plain: 'Why it matters' },
  'audit.severity.note': {
    expert: 'note',
    plain: 'Note: the sheet gives a sound basis, and nothing in it says otherwise',
  },
  'audit.rb.RB0': { expert: 'label signature', plain: 'whether this is the sheet its maker signed' },
  'audit.rb.RB1': {
    expert: 'run seed',
    plain: 'the random seed, which can let someone rebuild the release',
  },
  'audit.rb.RB2': { expert: 'row count', plain: 'how many rows the real table has' },
  'audit.rb.RB3': {
    expert: 'input fingerprint',
    plain: 'a fingerprint of the real table, which can test who is in it',
  },
  'audit.rb.RB4': {
    expert: 'measurements on the real table',
    plain: 'scores worked out on the real table',
  },
  'audit.rb.RB5': {
    expert: 'ε cross-check',
    plain: 'whether the privacy promise was checked a second, independent way',
  },
  'audit.rb.RB6': {
    expert: 'domain (value ranges and categories)',
    plain: 'the list of possible values, which may come from the real data',
  },
  'audit.rb.RB7': { expert: 'contribution bound', plain: 'how many rows one person may have' },
  'audit.rb.RB8': {
    expert: 'public invariants',
    plain: 'figures kept exactly as they are in the real table',
  },
  'audit.rb.RB9': { expert: 'discretization', plain: 'how numbers were cut into ranges' },
  'audit.rb.RB10': { expert: 'amplification', plain: 'a privacy boost claimed from sampling' },
  'audit.rb.RB11': {
    expert: 'relational unit of privacy',
    plain: 'who the promise protects across linked tables',
  },
  'audit.rb.RB12': { expert: 'foreign-key degree', plain: 'how many linked rows each person has' },
  'audit.rb.RB13': {
    expert: 'join cardinality',
    plain: 'exact row counts of the linked tables',
  },
  'audit.rb.RB14': {
    expert: 'cross-table fingerprint',
    plain: 'a fingerprint that links the tables together',
  },
  'audit.rb.RB15': {
    expert: 'empirical-audit claim',
    plain: 'the leak test the sheet says was run',
  },
  'audit.rb.other': { expert: 'release-boundary check', plain: 'another release check' },
  'audit.zeroNote': {
    expert:
      'A check that finds nothing has not detected that channel with this method; it does not show the release is free of it.',
    plain: 'If a check finds nothing, it did not spot that giveaway. That is not proof it is not there.',
  },

  // ------------------------------------------------------------------ releases as jobs (F1)
  'jobs.reconnected': {
    expert:
      'Reconnected to the release that was running before the refresh. Its stages are replayed from the server; nothing was re-run or charged again.',
    plain:
      'Picked up the release that was running before you refreshed. Its steps are shown again from the server’s copy; nothing was run or charged twice.',
  },
  'jobs.chargedAtStart': { expert: 'charged at start', plain: 'budget taken at the start' },
  'jobs.chargedAtStartTitle': {
    expert:
      'The ledger records the release’s whole budget when it is submitted, before any row is read: it covers both of its fits (the audited fit and the clean utility fit), each run at half the target ε. The release ε its sheet proves is computed at the end and is never larger.',
    plain:
      'The logbook records the full privacy budget the moment a release starts, before any of your data is read. A release looks at your data twice (once to test it, once to build the table you get), so each look gets half of what you asked for and the whole release costs exactly that. The promise worked out at the end is never bigger.',
  },
  'jobs.releaseEps': { expert: 'release ε (both fits)', plain: 'whole release' },
  'jobs.releaseEpsTitle': {
    expert:
      'The signed sheet’s total_proved_eps: every charge of both fits composed. The proved ε beside it is the audited fit’s own, the one the audit is read against.',
    plain:
      'What the whole release costs: both looks at your data added up the careful way. The other number is the tested copy on its own.',
  },
  'jobs.cancelFailed': {
    expert:
      'The release is still running on the server and its ε is spent; the console is still following it.',
    plain: 'The release is still running and its budget is used; the page is still following it.',
  },
  'jobs.busy': {
    expert:
      'The server is already running as many releases as it holds for you; nothing was charged. A cancelled release counts until it reaches its next stage. Try again shortly.',
    plain:
      'The server is busy with your other releases; nothing was charged. A release you stopped still counts until its current step ends. Try again in a moment.',
  },
  'jobs.sweepInterrupted': {
    expert:
      'The ε sweep was interrupted by the refresh: only the release that was running is resumed. Start the sweep again for the remaining budgets.',
    plain:
      'The refresh interrupted the run of several budgets: only the one that was running is picked up again. Start it again for the rest.',
  },
  'jobs.gone': {
    expert:
      'This release is no longer held by the server (it finished more than 30 minutes ago, or the server restarted). Its ε stays spent.',
    plain:
      'The server no longer keeps this release (it ended over 30 minutes ago, or the server was restarted). The privacy budget it used is still spent.',
  },

  // ------------------------------------------------------------------ release history (F2)
  'releases.headerLink': { expert: 'Releases', plain: 'Releases' },
  'releases.openSaved': { expert: 'Open it in release history →', plain: 'Open it in your releases →' },
  'releases.eyebrow': { expert: 'Release history', plain: 'Your releases' },
  'releases.title': { expert: 'Releases', plain: 'Your releases' },
  'releases.intro': {
    expert:
      'Every release you completed here, kept for you only: reopen one, compare two side by side, and download its synthetic table, signed sheet and capsule. Nothing is re-run, and a download charges no ε.',
    plain:
      'The releases you finished here, kept for you only. Open one again, put two side by side, or download its synthetic table, its signed sheet and its capsule. Nothing is run again, and downloading uses no privacy budget.',
  },
  'releases.listTitle': { expert: 'Your releases', plain: 'Your releases' },
  'releases.empty': {
    expert: 'No release is stored for you yet.',
    plain: 'You have no saved release yet.',
  },
  'releases.loading': { expert: 'Reading the release history…', plain: 'Loading your releases…' },
  'releases.loadFailed': {
    expert: 'The release history could not be read.',
    plain: 'Your releases could not be loaded.',
  },
  'releases.memoryTag': { expert: 'kept in memory only', plain: 'not saved to disk' },
  'releases.memoryTagTitle': {
    expert:
      'Not written to disk: lost when the service restarts. Its domain was read from the table, a channel reads as a leak, or the service keeps no release on disk.',
    plain:
      'This one is not saved to disk, so it goes when the server restarts. Download what you need now.',
  },
  'releases.compare': { expert: 'Compare the two selected', plain: 'Compare the two you picked' },
  'releases.compareHint': {
    expert: 'Select exactly two releases to compare them.',
    plain: 'Pick exactly two releases to put them side by side.',
  },
  'releases.open': { expert: 'Open', plain: 'Open' },
  'releases.col.dataset': { expert: 'dataset', plain: 'table' },
  'releases.col.mechanism': { expert: 'mechanism', plain: 'method' },
  'releases.col.proved': { expert: 'ε proved', plain: 'privacy promised' },
  'releases.col.charged': { expert: 'ε charged', plain: 'budget used' },
  'releases.col.target': { expert: 'ε target', plain: 'budget asked for' },
  'releases.col.audited': { expert: 'ε audited', plain: 'leak our test measured' },
  'releases.col.ceiling': { expert: 'audit ceiling', plain: 'most this test could catch' },
  'releases.col.delta': { expert: 'δ', plain: 'chance the promise fails (delta)' },
  'releases.col.rows': { expert: 'rows', plain: 'rows' },
  'releases.col.created': { expert: 'created', plain: 'made' },
  'releases.col.verdicts': { expert: 'channels', plain: 'what the checks found' },
  'releases.col.domain': { expert: 'domain source', plain: 'where the column ranges came from' },
  'releases.col.tstr': { expert: 'TSTR F1', plain: 'usefulness (train on synthetic, test on real)' },
  'releases.col.trtr': { expert: 'TRTR F1', plain: 'usefulness of the real data, for comparison' },
  'releases.col.mia': { expert: 'MIA AUC', plain: 'membership guessing score' },
  'releases.col.corr': { expert: 'correlation error', plain: 'pattern drift' },
  'releases.col.field': { expert: 'field', plain: 'what' },
  'releases.back': { expert: '← all releases', plain: '← all your releases' },
  'releases.notFound': {
    expert: 'No such release here, or it is not yours.',
    plain: 'This release is not here, or it is not yours.',
  },
  'releases.downloads': { expert: 'Downloads', plain: 'Download' },
  'releases.download.synthetic.csv': { expert: 'Synthetic table (CSV)', plain: 'Synthetic table (CSV)' },
  'releases.download.sheet.json': { expert: 'Signed sheet (JSON)', plain: 'Signed data sheet (JSON)' },
  'releases.download.capsule.html': { expert: 'Capsule (HTML)', plain: 'Self-checking capsule (HTML)' },
  'releases.downloadNote': {
    expert:
      'Each file is the bytes stored when the release completed. Cells are not altered: one that begins with = is served as written, so open the CSV in a spreadsheet with care.',
    plain:
      'Each file is exactly what was saved when the release finished. Nothing in it is changed, so if a cell starts with = a spreadsheet may treat it as a formula: open it with care.',
  },
  'releases.downloadFailed': { expert: 'The download failed.', plain: 'The download did not work.' },
  'releases.previewTitle': { expert: 'Synthetic table', plain: 'The synthetic table' },
  'releases.kpi.proved': { expert: 'ε · PROVED', plain: 'PRIVACY PROMISED' },
  'releases.kpi.provedLabel': {
    expert: 'The total ε the accountant proved, from the signed sheet.',
    plain: 'How much privacy the maths promises, read from the signed sheet.',
  },
  'releases.kpi.charged': { expert: 'ε · CHARGED', plain: 'BUDGET USED' },
  'releases.kpi.chargedLabel': {
    expert: 'What the ledger recorded at submission; the proved ε is never larger.',
    plain: 'What the logbook took when the release started. The promise is never bigger.',
  },
  'releases.kpi.audited': { expert: 'ε · AUDITED', plain: 'LEAK OUR TEST MEASURED' },
  'releases.kpi.auditedLabel': {
    expert: 'The audit’s lower bound; read it with the ceiling beside it.',
    plain: 'What our test measured. It cannot see past the ceiling beside it.',
  },
  'releases.kpi.ceiling': { expert: 'AUDIT · CEILING', plain: 'MOST THIS TEST COULD CATCH' },
  'releases.kpi.ceilingLabel': {
    expert: 'The largest ε this audit could have certified.',
    plain: 'The biggest leak this test is able to show.',
  },
  'releases.kpi.source': {
    expert: 'Read from the release’s signed sheet and its ledger charge; nothing is recomputed.',
    plain: 'Taken from the signed sheet and the logbook entry; nothing is worked out again.',
  },
  'releases.compareTitle': { expert: 'Two releases side by side', plain: 'Two releases side by side' },
  'releases.compareCaption': {
    expert: 'Each row compares one field of the two releases, read from their signed sheets.',
    plain: 'Each row puts the same field of the two releases next to each other.',
  },
  'releases.differs': { expert: 'differs', plain: 'differs' },
  'releases.differsNote': {
    expert: 'The two releases differ on this row.',
    plain: 'The two releases are different here.',
  },
  'releases.compareNeedsTwo': {
    expert: 'Comparing needs two releases that are both yours.',
    plain: 'To compare, both releases must be yours and still saved.',
  },
} satisfies Record<string, Term>

export type TermKey = keyof typeof TERMS

/** Wording that carries values. Each takes the values from the caller; none hard-codes one. */
export const PHRASES = {
  'channels.leaks': {
    expert: (n: number) => `${n} leak${n === 1 ? '' : 's'}`,
    plain: (n: number) => `${n} leak${n === 1 ? '' : 's'} found`,
  },
  'channels.uncovered': {
    expert: (n: number) => `0 leaks · ${n} not covered`,
    plain: (n: number) => `no leak found · ${n} not covered`,
  },
  'channels.footer': {
    expert: (proved: string, configs: number) =>
      `Proved ε${proved ? ` = ${proved}` : ''} covers the table (C1) only. The right-hand figures are audited ε (naive | mitigated form) for each kind of channel, from ${configs} preregistered channel-audit configuration${configs === 1 ? '' : 's'} — evidence about the channel, not a measurement of this release.`,
    plain: (proved: string, configs: number) =>
      `The privacy promise${proved ? ` (ε = ${proved})` : ''} covers the made-up table only. The right-hand figures are how much each kind of extra detail leaked in our separate tests (as published | after the fix), across ${configs} planned test setup${configs === 1 ? '' : 's'}. They describe that kind of detail in general, not this release.`,
  },
  // An external sheet's epsilon is only what the uploaded file says: SynthProof proved nothing
  // about that release, whatever its signature (F3 review).
  'channels.footerDeclared': {
    expert: (declared: string, configs: number) =>
      `${declared ? `The sheet declares ε = ${declared}; SynthProof did not prove it.` : 'The sheet declares no ε that could be read.'} Whatever ε covers, it covers the table (C1) only. The right-hand figures are audited ε (naive | mitigated form) for each kind of channel, from ${configs} preregistered channel-audit configuration${configs === 1 ? '' : 's'} — evidence about the channel, not a measurement of this release.`,
    plain: (declared: string, configs: number) =>
      `${declared ? `The sheet says its privacy promise is ε = ${declared}; we did not check that promise.` : 'The sheet gives no privacy promise we could read.'} Any such promise covers the made-up table only. The right-hand figures are how much each kind of extra detail leaked in our separate tests (as published | after the fix), across ${configs} planned test setup${configs === 1 ? '' : 's'}. They describe that kind of detail in general, not this release.`,
  },
  'frontier.trtr': {
    expert: (v: string) => `TRTR, this release (${v})`,
    plain: (v: string) => `trained on real data, this release (${v})`,
  },
  'range.exceeded': {
    expert: (proved: string, ceiling: string) =>
      `Proved ε (${proved}) exceeds audit reach (${ceiling}). The audit could NOT have certified this claim.`,
    plain: (proved: string, ceiling: string) =>
      `The privacy promise (${proved}) is bigger than anything this test can measure (${ceiling}). The test could not have confirmed it.`,
  },
  'range.within': {
    expert: (ceiling: string) => `Proved ε is within the empirical detection ceiling (${ceiling}).`,
    plain: (ceiling: string) =>
      `The privacy promise is within what this test can measure (up to ${ceiling}).`,
  },
  // The two below are rendered only in plain mode: the expert view keeps its own richer markup
  // in AuditRange.tsx (values set in monospace), so their expert forms are compact fallbacks.
  'range.plainAudited': {
    expert: (audited: string, p: string, _zero: boolean) =>
      `ε_audited = ${audited}${p ? ` (p = ${p})` : ''}`,
    plain: (audited: string, p: string, zero: boolean) =>
      zero
        ? `Our test found no clear sign of leakage${p ? ` (p = ${p})` : ''}. That does not mean there is none: it means this test could not show any.`
        : `Our test showed leakage of at least ε = ${audited}.`,
  },
  'range.plainCeiling': {
    expert: (ceiling: string, proved: string) => `ceiling ${ceiling}, proved ${proved}`,
    plain: (ceiling: string, proved: string) =>
      `With this many planted test records, the test cannot show a leak above ε ≈ ${ceiling}, even if the release were a straight copy of the real data${proved ? `. That is below the promised ${proved}: the gap comes from the test's limits and says nothing either way about the release.` : '.'}`,
  },
  'log.utility': {
    expert: (tstr: string, trtr: string) => `TSTR ${tstr} vs TRTR ${trtr}`,
    plain: (tstr: string, trtr: string) =>
      `accuracy trained on synthetic ${tstr} vs trained on real ${trtr}`,
  },
  'upload.textCode': {
    expert: (column: string, codes: string, share: string) =>
      `Column ${column} is numeric (${share} of values parse as numbers) but holds text code ${codes}.`,
    plain: (column: string, codes: string, share: string) =>
      `Column ${column} is mostly numbers (${share}) but also holds the text ${codes}.`,
  },
  'upload.treatAsMissing': {
    expert: (codes: string, column: string) =>
      `treat ${codes} as missing (rows kept; a public ${column}__missing column is added)`,
    plain: (codes: string, column: string) =>
      `${codes} means “no value” (rows kept; a yes/no column ${column}__missing is added)`,
  },
  'upload.rows': {
    expert: (n: number) => `${n} row${n === 1 ? '' : 's'} in the file`,
    plain: (n: number) => `${n} row${n === 1 ? '' : 's'} in your file`,
  },
  'upload.cost': {
    expert: (profile: string, synthesis: string) =>
      `Estimating the domain spends ε = ${profile}; synthesis gets ε = ${synthesis}.`,
    plain: (profile: string, synthesis: string) =>
      `Finding the possible values spends ${profile} of the budget; making the table gets ${synthesis}.`,
  },
  'upload.threshold': {
    expert: (t: string) =>
      `A category needs a noisy count of at least ${t} to survive, so one held by fewer records than about that is suppressed.`,
    plain: (t: string) => `A value needs about ${t} people sharing it to be kept.`,
  },
  'upload.bins': {
    expert: (n: number) =>
      `Bounds are read off a public grid of ${n} bins inside each outer range.`,
    plain: (n: number) =>
      `The range is found on a fixed grid of ${n} steps inside the widest range you gave.`,
  },
  'upload.done': {
    expert: (name: string, source: string, rows: number | null) =>
      `Uploaded ${name}${rows === null ? '' : `: ${rows} rows kept`}; the release will sign domain_source = ${source}.`,
    plain: (name: string, source: string, rows: number | null) =>
      `Uploaded ${name}${rows === null ? '' : `: ${rows} rows kept`}. Its sheet will say: ${source}.`,
  },
  'upload.unlisted': {
    expert: (column: string, n: number, share: string) =>
      `Column ${column} is numeric (${share} of values parse as numbers) but holds ${n} distinct non-numeric value${n === 1 ? '' : 's'}, too many to list here. A numerical column is refused until each is declared a missing code: type them below, or make the column categorical.`,
    plain: (column: string, n: number, share: string) =>
      `Column ${column} is mostly numbers (${share}) but also holds ${n} different text value${n === 1 ? '' : 's'}, too many to show. Type the ones that mean “no value” below, or treat the column as categories.`,
  },
  'upload.passing': {
    expert: (k: number, fit: number, t: string) =>
      `With about ${fit} rows to fit on (after the holdout), at most ${k} categor${k === 1 ? 'y' : 'ies'} of a DP-estimated column can each hold ${t} of them. A column with more categories of similar size can lose them all, and the release then fails.`,
    plain: (k: number, fit: number, t: string) =>
      `With about ${fit} rows to learn from, at most ${k} categor${k === 1 ? 'y' : 'ies'} per estimated column can have ${t} people each. If yours has more of about the same size, they can all be dropped and the release fails.`,
  },
  'realReleases.seedRange': {
    expert: (min: number, max: number, singletons: number, runs: number, k: number, n: number) =>
      `released ${min === max ? `${min}` : `${min}–${max}`} of ${singletons} one-person incomes over ${runs} run${runs === 1 ? '' : 's'}; the largest income in ${k} of ${n}`,
    plain: (min: number, max: number, singletons: number, runs: number, k: number, n: number) =>
      `put out ${min === max ? `${min}` : `${min}–${max}`} of the ${singletons} incomes held by just one real person, over ${runs} run${runs === 1 ? '' : 's'}; the very largest income in ${k} of ${n}`,
  },
  'audit.shape': {
    expert: (rows: number, cols: number) =>
      `The release: ${rows} row${rows === 1 ? '' : 's'}, ${cols} column${cols === 1 ? '' : 's'}.`,
    plain: (rows: number, cols: number) =>
      `The release has ${rows} row${rows === 1 ? '' : 's'} and ${cols} column${cols === 1 ? '' : 's'}.`,
  },
  'audit.rowCount': {
    expert: (exact: boolean, source: number, release: number) =>
      exact
        ? `C2 leak: the release has exactly as many rows as the source table (${source}), so it publishes the private row count.`
        : `C2 not detected: the release has ${release} rows and the source ${source}, not the exact count.`,
    plain: (exact: boolean, source: number, release: number) =>
      exact
        ? `The release has exactly as many rows as your table (${source}). That gives away how many people are in it, and so whether one person is.`
        : `The release has ${release} rows and your table ${source}, so it does not copy your exact row count. This check looks only for an exact match, so a count close to yours can still give it away.`,
  },
  'audit.columns': {
    expert: (common: number, releaseOnly: number, sourceOnly: number) =>
      `${common} column${common === 1 ? '' : 's'} in both, compared by name; ${releaseOnly} only in the release, ${sourceOnly} only in the source.`,
    plain: (common: number, releaseOnly: number, sourceOnly: number) =>
      `${common} column${common === 1 ? '' : 's'} with the same name in both were compared; ${releaseOnly} appear only in the release and ${sourceOnly} only in your table.`,
  },
  'audit.extremes': {
    expert: (checked: number, reproduced: number, rare: number, threshold: number) =>
      `C3: ${reproduced} of ${checked} source extremes reappear in the release; ${rare} of them held by at most ${threshold} people.`,
    plain: (checked: number, reproduced: number, rare: number, threshold: number) =>
      `Of the ${checked} smallest and largest values in your table, ${reproduced} appear in the release too; ${rare} of those belong to at most ${threshold} people.`,
  },
  'audit.records': {
    expert: (
      informative: boolean,
      copies: boolean,
      columns: number,
      matchShare: string,
      reproduced: number,
      unique: number,
      reproducedShare: string,
    ) =>
      informative
        ? `Whole rows, on the ${columns} columns both tables have: ${matchShare} of release rows equal a source row, and ${reproduced} of the source's ${unique} unique rows (${reproducedShare}) reappear${copies ? ' (copies records)' : ''}. No chance control: evidence, not proof.`
        : `Whole rows, on the ${columns} columns both tables have: ${matchShare} of release rows equal a source row, but most source rows are not unique on these columns, so a match says nothing and no verdict is given.`,
    plain: (
      informative: boolean,
      copies: boolean,
      columns: number,
      _matchShare: string,
      reproduced: number,
      unique: number,
      reproducedShare: string,
    ) =>
      informative
        ? `Whole rows: ${reproduced} of the ${unique} one-of-a-kind rows in your table (${reproducedShare}) show up in the release${copies ? '. That looks like copied records' : ''}. A fair release can repeat a real row by luck, so this points at copying; it does not prove it.`
        : `Whole rows: most rows in your table are not one of a kind on the ${columns} shared columns, so matching rows tell us nothing here.`,
  },
  'audit.extreme': {
    expert: (column: string, side: 'min' | 'max', rare: boolean, threshold: number) =>
      `${column}: the source ${side === 'min' ? 'minimum' : 'maximum'} is reproduced${rare ? `, a rare extreme held by at most ${threshold} people` : ''}.`,
    plain: (column: string, side: 'min' | 'max', rare: boolean, threshold: number) =>
      `${column}: the ${side === 'min' ? 'smallest' : 'largest'} value in your table appears in the release${rare ? `, and it belongs to at most ${threshold} people` : ''}.`,
  },
  'audit.valueSet': {
    expert: (
      column: string,
      distinct: number,
      share: string,
      singlesReleased: number,
      singles: number,
      copies: boolean,
      informative: boolean,
    ) =>
      `${column}: ${share} of ${distinct} distinct released values are in the source's value set${copies ? ' (copies the private value set)' : informative ? '' : ' (too few distinct values to say)'}; ${singlesReleased} of ${singles} one-person values released.`,
    plain: (
      column: string,
      distinct: number,
      share: string,
      singlesReleased: number,
      singles: number,
      copies: boolean,
      informative: boolean,
    ) =>
      `${column}: ${share} of the ${distinct} different values in the release are real values from your table${copies ? ', so it copies them' : informative ? '' : ' (too few different values to tell)'}; it repeats ${singlesReleased} of the ${singles} values only one real person has.`,
  },
  'audit.findingsSummary': {
    expert: (total: number, leaks: number, unverifiable: number, notes: number, outside: number) =>
      `${total} boundary finding${total === 1 ? '' : 's'}: ${leaks} leak${leaks === 1 ? '' : 's'}, ${unverifiable} unverifiable, ${notes} note${notes === 1 ? '' : 's'}; ${outside} not in a channel row above.`,
    plain: (total: number, leaks: number, unverifiable: number, notes: number, outside: number) =>
      `The release checks found ${total} thing${total === 1 ? '' : 's'}: ${leaks} giveaway${leaks === 1 ? '' : 's'}, ${unverifiable} that cannot be checked from the release alone, and ${notes} note${notes === 1 ? '' : 's'}. ${outside} of them ${outside === 1 ? 'is' : 'are'} not in the list above.`,
  },
  'audit.sheetRows': {
    expert: (declared: number, matches: boolean) =>
      `The sheet declares ${declared} rows; ${matches ? 'the release has exactly that many' : 'the release has a different number'}.`,
    plain: (declared: number, matches: boolean) =>
      `The sheet says the table has ${declared} rows; ${matches ? 'the release has exactly that many' : 'the release has a different number'}.`,
  },
  'jobs.cancelRequested': {
    expert: (eps: number) =>
      `Cancel requested: the release stops at its next stage, and one already past its last stage still finishes. ε ${eps} was charged when it was submitted and stays spent.`,
    plain: (eps: number) =>
      `Asked to stop: it stops at its next step, or finishes if it was already on its last one. The privacy budget of ${eps} taken at the start is still spent.`,
  },
  'jobs.cancelledNote': {
    expert: (eps: number) =>
      `Cancelled. ε ${eps} was charged when this release was submitted and stays spent: cancelling stops the work, it does not refund the budget.`,
    plain: (eps: number) =>
      `Stopped. The privacy budget of ${eps} taken when you started this release is still spent: stopping does not give it back.`,
  },
  'releases.selectLabel': {
    expert: (mechanism: string, dataset: string, created: string) =>
      `Select the ${mechanism} release of ${dataset} made ${created}`,
    plain: (mechanism: string, dataset: string, created: string) =>
      `Pick the ${mechanism} release of ${dataset} made ${created}`,
  },
  'releases.verdictCounts': {
    expert: (leak: number, unverifiable: number, outside: number, inside: number, withheld: number) =>
      `${leak} leak · ${unverifiable} unverifiable · ${outside} outside ε · ${inside} inside · ${withheld} withheld`,
    plain: (leak: number, unverifiable: number, outside: number, inside: number, withheld: number) =>
      `${leak} flagged as a leak, ${unverifiable} cannot be checked, ${outside} outside the promise, ${inside} covered, ${withheld} not published`,
  },
  'releases.previewCaption': {
    expert: (shown: number, total: number) =>
      `The first ${shown} of ${total} rows of the synthetic table, as the CSV holds them.`,
    plain: (shown: number, total: number) =>
      `The first ${shown} of the ${total} rows of the synthetic table, exactly as the file has them.`,
  },
} satisfies Record<string, { expert: (...a: never[]) => string; plain: (...a: never[]) => string }>

export type PhraseKey = keyof typeof PHRASES
