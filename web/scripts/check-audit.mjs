// Fail on any npm advisory that is not on the reviewed exception list, or whose exception expired.
//
// `npm audit` has no ignore mechanism, so the alternatives were a gate that is off (warn only) or
// a gate that blocks on an advisory with no fix. This keeps the gate on: every exception names the
// advisory, says why it is not reachable here, and expires, after which the build fails again until
// someone looks. Production dependencies get no exceptions at all (CI runs
// `npm audit --omit=dev` separately).
//
//   node scripts/check-audit.mjs
import { execSync } from 'node:child_process'
import { readFileSync } from 'node:fs'

const allow = JSON.parse(readFileSync(new URL('../audit-allowlist.json', import.meta.url), 'utf8'))
let report
try {
  report = JSON.parse(execSync('npm audit --json', { encoding: 'utf8', stdio: ['ignore', 'pipe', 'ignore'] }))
} catch (e) {
  // npm exits non-zero when it finds anything; the JSON is still on stdout.
  report = JSON.parse(e.stdout)
}

const today = new Date().toISOString().slice(0, 10)
const problems = []
const seen = new Set()
for (const [name, vuln] of Object.entries(report.vulnerabilities ?? {})) {
  for (const via of vuln.via) {
    if (typeof via === 'string') continue // reached through another package; reported there
    const id = via.url?.split('/').pop()
    seen.add(id)
    const entry = allow.advisories.find((a) => a.id === id)
    if (!entry) problems.push(`${name}: ${id} (${via.severity}) "${via.title}" is not on the exception list`)
    else if (entry.expires < today) problems.push(`${name}: the exception for ${id} expired on ${entry.expires}`)
  }
}
for (const a of allow.advisories) {
  if (!seen.has(a.id)) problems.push(`exception for ${a.id} is no longer needed: remove it`)
}

if (problems.length) {
  console.error('npm audit check failed:\n  ' + problems.join('\n  '))
  process.exit(1)
}
console.log(`npm audit: ${seen.size} advisory(ies), all on the reviewed exception list and unexpired.`)
