# W14l — amendments

## A1 (2026-11-13): sampling the two control releases when the input is under 2,000 rows

**What happened.** Running the two cells that need no library (the verbatim positive control and
the `dp_histogram_public` negative control) failed in 1 of 30 runs each with
`ValueError: Cannot take a larger sample than population when 'replace=False'`. The base table has
1,968 rows; a run in which fewer than 32 of its 80 canaries are included has an input of under
2,000 rows, and both controls drew the fixed 2,000-row release from the input without replacement.
(About 4% of runs are expected to include fewer than 32 canaries, Binomial(80, 1/2).)

**What changes.** In these two cells only, the 2,000-row release is drawn **with replacement** when
the input has fewer than 2,000 rows, and without replacement otherwise. For the verbatim control
this is still a release of input rows; for `dp_histogram_public` it is post-processing of a
differentially private output and changes no guarantee. No library cell is affected: each library
samples its 2,000 rows from a fitted model, not from the input.

**When it was decided.** After the two crashes, and **before any library cell had produced a fit**
(the driver had a separate bug that skipped every library cell; it is fixed too). No bound had been
computed for any cell.

**How it is reported.** The preregistration says a failed fit counts as k incorrect guesses. That
rule was written for a library that fails, not for a harness bug, but it is the rule as committed.
So both control cells are scored **both ways**: as preregistered, with the crashed run counted as 10
incorrect guesses, and as amended, with that run re-run under A1. The predictions L1 and L2 are
scored on both, and if they differ, both outcomes are reported.
