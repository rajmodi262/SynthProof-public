NEW = {}

NEW[43] = r"""\IfFileExists{tables/numbers_w24.tex}{
\textbf{With ten times the runs, the bound holds far beyond the stated budget.} To test this
reading, a separate preregistered study repeated one cell, smartnoise-synth \texttt{mst} on the Texas
table, with \WtwentyfourRuns{} runs on fresh seeds and the same code. Before any run, we predicted
that the bound at $\varepsilon = 1$ would reach $0.9$, that it would remain positive at
$\varepsilon = 5$, that it would support an attack with a certified false-positive rate of at most
$0.5\,\%$, and that no excluded canary would appear. All \WtwentyfourRuns{} runs completed, and
\WtwentyfourHeld{} of \WtwentyfourPreds{} predictions held. Included canaries appeared in
\WtwentyfourInclSeen{} of \WtwentyfourIncl{} runs and excluded ones in \WtwentyfourExclSeen{} of
\WtwentyfourExcl{}. This certifies $\delta \ge \WtwentyfourDeltaOne{}$ at the stated
$\varepsilon = 1$, $\delta \ge \WtwentyfourDeltaFive{}$ at $\varepsilon = 5$, and a positive bound up
to $\varepsilon = \WtwentyfourMaxEps{}$. A pipeline stated as $(1, 10^{-9})$-DP is therefore not
$(\varepsilon, \delta)$-DP for any $\varepsilon \le 5$ unless $\delta \ge \WtwentyfourDeltaFive{}$,
and the end of the curves in Figure~\ref{fig:w15} reflects the limit of 200 runs, not of the leak.
}{}"""

NEW[44] = r"""\IfFileExists{tables/numbers_w22.tex}{
\textbf{Read as an attack, the same runs are a near-perfect membership test for the canary's
record.} Security practice reads leakage as attack success, so we restate the runs as a
membership-inference attack~\cite{shokri2017membership,carlini2021lira} with a single operating
point fixed in advance: guess that the canary's row was in the input if and only if its token
appears in the release. This re-expresses the same counts and was written down before it was
computed; it is not new evidence. Across the \WtwentytwoCells{} tested data-derived cells
(Table~\ref{tab:w22}, Appendix~\ref{app:tables}), the true-positive rate is \WtwentytwoMinTPR{} to
\WtwentytwoMaxTPR{}, the false-positive rate has a certified upper bound of at most
\WtwentytwoMaxFPRUpper{}, and the advantage is certified at no less than \WtwentytwoMinAdv{} to
\WtwentytwoMaxAdv{}, with joint confidence of 95\,\%. In all \WtwentytwoControls{} controls the
certified advantage is \WtwentytwoControlMaxAdv{}. With about ninety excluded runs per cell, the
smallest false-positive rate these runs can certify is about four per cent.
\IfFileExists{tables/numbers_w24.tex}{In the large cell above, the same attack has a true-positive
rate of at least \WtwentyfourTPRLower{} at a certified false-positive rate of at most
\WtwentyfourFPRUpper\,\%, with \WtwentyfourExclSeen{} false positives in \WtwentyfourExcl{} trials.}{}
}{}"""

NEW[45] = r"""\textbf{What this does not show.} \WfifteenNotTested{} cells completed fewer than 150 runs and are
reported as not tested, never as passing: dpmm and DataSynthesizer on all three real tables, and
synthcity on adult. These cells hit the four-hour limit per cell, exceeded the thirty-minute limit
per fit, or failed with an error (a type error inside dpmm, a date parser in DataSynthesizer that
rejects the canary token, and out-of-memory errors in DataSynthesizer and synthcity).
$\delta_{\mathrm{LB}}$ is a lower bound for these inputs and versions, not an estimate of the true
$\delta$.
}{}"""

NEW[46] = r"""\textbf{Yes. With nothing planted, a value held by one patient or one worker appears in the release
when that person is in the input, and never when they are not.} The studies above insert a fresh
token, and a reader may fairly ask whether a value built to occur nowhere else says anything about
real data. This preregistered study uses no token at all. Its tables are three real extracts of
2,000 rows: diabetes hospital records with the primary diagnosis code, and the NIST Massachusetts
and Texas excerpts with the industry code, the column that published releases leak in
Section~\ref{sec:published}. In each run we draw one real row whose value in that column is held by
no other row, and keep or remove that row with probability one half each; nothing in the row is
changed. On these tables \WtwentyfiveShareDiab\,\% of patients and
\WtwentyfiveShareNistMin--\WtwentyfiveShareNistMax\,\% of workers hold such a value. Seven
configurations read the list from the data, and nine are controls given a public list of every code
in the full source. There were \WtwentyfiveRuns{} runs in all, of which \WtwentyfiveFailed{} failed
(Figure~\ref{fig:w25})."""

NEW[47] = r"""All three predictions held. Every data-derived cell certifies $\delta_{\mathrm{LB}}(1)>10^{-3}$
(\WtwentyfiveNOneHeld{} of \WtwentyfiveNOneTested{}), every control certifies zero
(\WtwentyfiveNTwoHeld{} of \WtwentyfiveNTwoTested{}), and in no data-derived cell did the value of a
removed person ever appear (\WtwentyfiveNThreeHeld{} of \WtwentyfiveNThreeTested{}, with at least
\WtwentyfiveExclMin{} removals per cell). smartnoise-synth \texttt{mst} certifies
$\delta\ge\WtwentyfiveMstMin{}$ to $\WtwentyfiveMstMax{}$, and DPSynth given a list read from the
data certifies \WtwentyfiveDpsMin{} to \WtwentyfiveDpsMax{}. mostlyai-engine in its DP mode, whose
rare-value protection is meant to prevent exactly this, released a one-patient diagnosis in
\WtwentyfiveMostlySeen{} of \WtwentyfiveMostlyIncl{} runs that included the patient and certifies
\WtwentyfiveMostly{}, as the threshold arithmetic of Section~\ref{sec:suppression} predicts. In the
controls, a code appears just as often whether or not its holder is present, because the public
list contains it either way."""

NEW[48] = r"""\textbf{At every budget tested, in every release on the package index and across every installable
generator, the data-derived list is the rule rather than the exception.}"""

NEW[49] = r"""\emph{Budgets.} On smartnoise-synth's default path with \texttt{mst}, across \SweepReleases{}
releases from $\varepsilon = 0.1$ to $\varepsilon = 30$, every release contained values planted in
its own input, and decoys appeared \SweepDecoyHits{} times. Raising the budget by more than two
orders of magnitude does not stop the copying, as Proposition~\ref{prop:noise} predicts: the budget
changes how often a listed value is drawn, not whether it is on the list. What the budget does
change is how much of a release is affected (Figure~\ref{fig:sweep}). The share of released rows
carrying a name held by one person falls from \SweepShareLowEps\% at $\varepsilon = 0.1$ to
\SweepShareHighEps\% at $\varepsilon = 30$, compared with \SweepShareInput\% in the input (rank
correlation \SweepSpearman{}). \PredictionsJHeld{} of \PredictionsJTotal{} predictions held. The one
that failed concerned the \emph{count} of distinct planted values, which peaks in the middle of the
range; our prediction had conflated it with the share of rows. In dpmm's \texttt{mst} and
synthcity's \texttt{privbayes}, \LibSweepReleases{} completed releases copy at every budget tested,
with \LibSweepDecoyHits{} decoys. In dpmm the share falls with the budget, from \DpmmShareLowEps\% to
\DpmmShareHighEps\%. In synthcity it does not fall, staying between \SynthcityShareMin\% and
\SynthcityShareMax\%, close to the \UniformLimit\% of a uniform draw over the list. That prediction
failed, and we did not test why (\PredictionsKHeld{} of \PredictionsKTotal{} held; smartnoise-synth
at $\varepsilon = 0.01$ raised \texttt{BinTransformer could not find bounds} on all
\LibSweepFailed{} attempts)."""
