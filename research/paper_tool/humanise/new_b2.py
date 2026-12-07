NEW = {}

NEW[22] = r"""A deterministic threshold is the special case $q=1$: raising $k$ changes who is exposed, not
whether anyone is. Without differential privacy, mostlyai-engine's default call draws its threshold
uniformly from $\{5,6,7\}$ (as its source shows), so a value held by exactly five records is listed
with probability $q=1/3$, and never once one of its holders is removed. What does remove the zero is
a threshold on a \emph{noisy} count whose noise has unbounded support, so that even a count of $k-1$
can still pass. This is the thresholded Laplace histogram~\cite{korolova2009releasing,gopi2020dpsu}."""

NEW[23] = r"""The threshold is the only difference between this list and a leaking one. In its DP mode,
mostlyai-engine uses the same mechanism with a threshold of five and a per-column budget of
$\varepsilon/\WtwentythreeSplits{}$ (Section~\ref{sec:prevalence}). At $\varepsilon=1$ and
$\delta_d=10^{-6}$ the proposition requires $\tau\approx\WtwentysixTauMostly{}$, and with a threshold
of five a category held by one record passes with probability \WtwentythreeImpliedDefault{}. The
rule $\tau\ge 1+\ln(1/(2\delta))/\varepsilon$ can be checked from a library's parameters alone."""

NEW[24] = r"""Even when the auditor cannot run the generator at all, the same structural zero applies to every
record whose value is unique in the source table."""

NEW[25] = r"""The release-only bound is weak by design. One release can never certify more than $\alpha$, because
the worst case for Markov's inequality is a value that appears either in every release or in none.
We report the larger of the single-release and pooled bounds, each at level $\alpha/2$, so a single
release certifies at most $\alpha/2$. The bound's premise, a data-derived list, has to be shown for
each library from its source; where we could trace it we say so, and elsewhere we mark the bound as
conditional. Our literature searches found no earlier statement of this bound. It is a short
consequence of Proposition~\ref{prop:witness}, and we use it as a measurement rather than as a
theoretical contribution."""

NEW[26] = r"""We also use one-run auditing~\cite{steinke2023onerun}. In each run, fresh canaries are drawn (rare
amounts and names, each held by one inserted row), and each canary is included independently with
probability one half. The auditor guesses ``included'' for every canary whose value appears in the
release. If the mechanism is $(\varepsilon,\delta)$-DP, the number of correct guesses among $r$ is
dominated by a binomial with success probability $e^{\varepsilon}/(1+e^{\varepsilon})$, so a count
too large for that binomial rules $\varepsilon$ out at confidence $1-\alpha$. The number of guesses
per run is fixed in advance, and a run in which fewer canaries appear counts its missing guesses as
wrong. Canaries are never reused, so runs pool by parallel composition, and $\delta$ is each
library's own default, charged by a union bound. With $r$ guesses, all of them correct, and
$\delta=0$, the largest $\varepsilon$ the audit can certify at confidence $1-\alpha$ is
$\varepsilon_{\max}(r)=\ln\bigl(\alpha^{1/r}/(1-\alpha^{1/r})\bigr)$. As a corollary of Steinke et
al.~\cite{steinke2023onerun}, this grows only as $\ln(r/\ln(1/\alpha))$. A certified $\varepsilon$
that reaches this ceiling therefore measures the number of guesses, not the size of the leak, and
this is why we lead with $\delta$. The same holds for the runs of Proposition~\ref{prop:runs}:"""

NEW[27] = r"""A structural-zero leak has an unbounded true $\varepsilon$, yet any $\varepsilon$ audit of it reports
a number that grows only with the logarithm of the run count. A $\delta$ certificate instead refutes
the claim at the budget it was made at, and the number of runs it needs grows as $e^{\varepsilon_s}$
divided by the size of the leak. In the large cell of Section~\ref{sec:delta} the bound is nearly
reached: its counts certify $\delta>0$ up to $\varepsilon=\WtwentyfourMaxEps{}$."""

NEW[28] = r"""\textsc{plantedbench} is a small Python package that depends only on numpy and pandas. It has two
modes."""

NEW[29] = r"""\textbf{The planted pair.} The benchmark consists of two tables, $A$ and $B$
(Figure~\ref{fig:design}), which have the same shape and generating distribution and differ only in
what is planted. Each has \TableRows{} rows, \PlantedRows{} of which carry its plants:
\PlantedAmounts{} amounts in a numeric column and \PlantedNames{} names in a text column, each held
by one person, plus a private minimum and maximum. No value planted in $A$ occurs in $B$, and vice
versa. A release generated from $A$ is therefore scored against $A$'s plants, which it may have
learned, and against $B$'s, which it can only produce by chance. In some rows the numeric column also
holds a non-numeric code, which leads several libraries to treat it as categorical. This is
deliberate: the pair shows which defaults \emph{can} release one-person values, not how often users
run into that condition. The certified results do not depend on this design, since the $\delta$
bounds hold on three real tables (Section~\ref{sec:delta}) and in releases published by others
(Section~\ref{sec:published}). For each release we count the planted amounts and names present,
whether the planted extremes appear, and the share of released values that belong to the table's
value set, separately for own and decoy plants. Two decision rules use an exact one-sided binomial
test at level $\alpha = \TestAlpha$. With no domain declared, a generator has no legitimate route to
the table's rare values. The first rule therefore tests own against decoy hits for an even split, and
scores \emph{copies} when every release holds an own plant and the test rejects; if decoys appear as
often as own plants, the control has failed and the verdict is \emph{inconclusive}. With a domain
declared, a correct DP histogram over the list still favours the values it observed, so the second
rule tests the share of own hits against $e^{\varepsilon}/(1+e^{\varepsilon})$, the most that a
mechanism at that budget may favour what it saw. Both rules replaced a simpler one after the
validation in Section~\ref{sec:validation} exposed its faults, and results that depend on them are
marked exploratory."""

NEW[30] = r"""\textbf{The certified mode.} Three commands implement Sections~\ref{sec:bounds}
and~\ref{sec:epsmethod}. \texttt{witness} runs the certified $\delta$ audit from start to finish:
given a base table and a command that runs the generator, it plants one canary per run, runs the
generator, and certifies $\delta_{\mathrm{LB}}$ for a new category, for a value outside a numeric
column's range, and for the release size. \texttt{audit-plan} and \texttt{audit-score} plant fresh
canaries for the one-run $\varepsilon$ audit, fix the number of guesses, and certify the bound. The
\texttt{make}, \texttt{score} and \texttt{controls} commands run the planted pair, and
\texttt{controls} runs the reference generators of Section~\ref{sec:validation} on the user's own
machine. Because nothing about the generator is inspected, any program that turns one CSV file into
another can be tested, including a hosted service."""

NEW[31] = r"""\textbf{Libraries and default paths.} We study the open-source Python libraries that release DP
synthetic tables: smartnoise-synth, dpmm, DataSynthesizer, synthcity, DPSynth~\cite{dpsynth}, dpart
and mostlyai-engine. By \emph{default path} we mean the call that a reader of each library's
quickstart would write. The data frame is passed in as read from CSV, with no column types and no
domain declared, so the library decides on its own what each column is. Versions are listed with
each result."""

NEW[32] = r"""\textbf{Tables.} Besides the planted pair, we use three real tables: the UCI adult census extract,
the UCI diabetes hospital records and a Texas hospital discharge extract. Each was subsampled once to
2,000 rows; the planted table, which has 1,900 rows once the code that crashes DataSynthesizer is
left out, is used whole. We also use a public excerpt from the NIST Collaborative Research Cycle
archive~\cite{nistcrc}. In the certified $\delta$ studies, a canary is a real row whose value in a
categorical column is replaced by a fresh token that occurs nowhere else."""

NEW[33] = r"""\textbf{Protocol.} Every study in Section~\ref{sec:results} was preregistered before any of its runs,
together with its predictions, thresholds and scoring rules, and each prediction is reported as held
or not held. A certified $\delta$ cell has 200 runs at the stated $\varepsilon = 1$ and the library's
own default $\delta$, and counts as \emph{tested} when at least 150 runs completed. A fit that has
produced no release after thirty minutes is recorded as failed, a cell stops after four hours of
summed fit time, and every failed run counts against the claim. Amendments were recorded before the
results they could affect were read. They were a Windows integer shim and a single worker for dpmm,
version pins for DataSynthesizer and synthcity, and training of the GAN cells on a graphics processor
with the same library versions. In the scan of Section~\ref{sec:prevalence} they were a corrected
configuration call for mostlyai-engine, whose documented dictionary form of its privacy setting
crashed every fit, a single thirty-minute attempt per fit, and two synthcity cells run in parallel
with another job. Results are reported together with the number of runs that completed."""

NEW[34] = r"""A benchmark that reports copying must be shown to report it only when copying is actually present.
Before looking at any library, we preregistered \ValidationPredictionsTotal{} predictions about
reference generators written to behave in known ways (Table~\ref{tab:validation},
Appendix~\ref{app:tables}). These were a generator that reads nothing but the public domain, DP
histograms over public bins, a generator that releases value lists read from the table, the table
itself, and partial copies of a stated fraction of its rows. Every prediction scored as held, but one
held vacuously. Its partial-copy control was mis-specified, and the rule in force at the time ignored
the decoy count, so the prediction could not have failed. This was a design defect, not a result,
and it is the reason the decoy-aware rule exists. Under the corrected rule the reference generators
behave as built (exploratory). The same table shows where the planted pair is blind: copying a tenth
of the rows is caught in every release, but copying a tenth of a percent is caught in only
\CopyPositiveTenthPercent{} of \CopyTrials{}. The pair is strong on copied value lists and weak on a
few copied rows. That limit belongs to the planted pair alone. The certified bounds are not screened
by it, because each rests on a single canary whose appearance is scored directly."""

NEW[35] = r"""\textbf{Yes. Public DP releases emit values held by one person in their source, and the release-only
bound certifies $\delta > 0$ from them without running anything.}"""

NEW[36] = r"""The NIST Collaborative Research Cycle archive~\cite{nistcrc} applies many deidentification
algorithms, DP among them, to public excerpts of community data~\cite{sen2023diverse}, and its
curators have measured privacy empirically across it~\cite{task2024fcsm}. It is a test that planting
cannot bias: its rare values are real, we chose none of them, and we reran nothing."""

NEW[37] = r"""\emph{Codes held by one person.} Before opening any release, we fixed a rule using only the
archive's three source excerpts: audit every column other than income (screened in
Appendix~\ref{app:screen}) that has at least ten values held by one person in each source. A single
column qualified, the industry code. Of the \WsixDpReleases{} DP releases that contain it,
\WsixWithCode{} emit at least one industry code held by one person in their own source. These span
\WsixAlgorithms{} algorithms from \WsixLibraries{} libraries, with up to \WsixMaxCodes{} such codes in
one release (Table~\ref{tab:indp}). Codes that occur in another state's source but not in a
release's own source appeared \WsixOtherOnly{} times, just as a generator that reads its list from
its own input would predict. Both predictions held. Industry codes come from a public code list, so
this result alone discloses no individual's industry; what it shows is that the released code set
was read from the private data."""

NEW[38] = r"""\emph{A bound from releases alone.} Proposition~\ref{prop:release} turns those counts into a lower
bound on $\delta$. Across the archive, \RbCertify{} of \RbConfigs{} published configurations certify
$\delta > 0$ (Table~\ref{tab:release-bound}). For \RbTraced{} of them the premise, a data-derived
list, was traced in the library's source; for the rest it is assumed and the bound is marked
conditional. Whatever it contains, a single release can certify at most \RbSingleMax{}, while
pooling a configuration's releases reaches \RbMax{}. These numbers are small compared with the
black-box bounds of Section~\ref{sec:delta}, because a release-only auditor cannot control which
values are rare, but each one still exceeds smartnoise-synth's default $\delta$ of $10^{-9}$ for MST
and AIM. We also examined \WnineteenReleases{} DP releases from three further NIST archives,
preregistered before any release was compared with its source (Table~\ref{tab:w19},
Appendix~\ref{app:tables}). Here the bound needs a \emph{closed} column, one in which every released
value is either a value of the source or a value of a published code list. Only the two releases of
the red-team archive had such a column, and both certify a positive bound (\WnineteenCertify{} of
\WnineteenReleases{}). In the other two archives the columns are coarsened or drawn from published
lists, so the premise cannot be observed, and we report no bound rather than a zero."""

NEW[39] = r"""\textbf{Every tested configuration that reads its category list from the data certifies a $\delta$
far above its stated value, on synthetic and real tables alike.} The study crosses eight
configurations with four tables, giving \WfifteenCells{} cells. Five configurations read their
category list from the data on their documented default path: smartnoise-synth \texttt{mst}, dpmm
\texttt{mst}, DataSynthesizer in correlated mode, synthcity \texttt{privbayes}, and DPSynth's MST
when given a list read from the data. The other three are controls: DPSynth's MST on its documented
path with a declared domain, a DP histogram over public bins, and smartnoise-synth \texttt{mst} given
public category lists. Three predictions were fixed in advance: every tested data-derived cell
certifies $\delta_{\mathrm{LB}}(1) > 10^{-3}$ (Q1), every tested control certifies zero (Q2), and no
excluded canary appears in a data-derived cell (Q3)."""

NEW[40] = r"""All three predictions held (Table~\ref{tab:w15}): Q1 in \WfifteenQOneHeld{} of
\WfifteenQOneTested{} tested data-derived cells, Q2 in \WfifteenQTwoHeld{} of \WfifteenQTwoTested{}
controls, and Q3 in \WfifteenQThreeHeld{} of \WfifteenQThreeTested{}. At the stated
$\varepsilon = 1$, the data-derived cells certify $\delta \ge \WfifteenMinLB{}$ to
$\WfifteenMaxLB{}$, whereas the libraries' own default $\delta$ is at most $10^{-5}$
(smartnoise-synth $10^{-9}$, DPSynth $10^{-6}$, dpmm $10^{-5}$). DataSynthesizer's and synthcity's
PrivBayes claim pure $\varepsilon$-DP, so any certified $\delta > 0$ contradicts their claim outright.
The leak holds on all three real tables, so it is not an artefact of our planted design. The
controls show why the bound can be trusted. In the DP histogram and in smartnoise-synth with public
lists, excluded canaries appear often, because a value on a public list can be sampled whether or not
anyone holds it, and the bound is zero. In DPSynth with a declared domain no canary appears at all,
and the bound is again zero. A positive bound needs the combination that only a data-derived list
produces: included canaries appear and excluded ones do not."""

NEW[41] = r"""\textbf{Numeric ranges leak the same way.} In each run, the canary row was also given a value well
above the maximum of a numeric column, and we recorded whether any released value in that column
exceeds the maximum of the table without the canary. The preregistration reported this channel
without a prediction. \WfifteenNumCertify{} of \WfifteenNumTested{} tested data-derived cells certify
$\delta_{\mathrm{LB}}(1)$ from \WfifteenNumMin{} to \WfifteenNumMax{} on this channel
(Table~\ref{tab:w15}), in smartnoise-synth, synthcity and DataSynthesizer, while
\WfifteenNumControlsZero{} of \WfifteenNumControls{} controls certify zero. In these pipelines the
released range follows the private maximum, so a release reveals whether a record with a value above
everyone else's was in the input. The other data-derived cells certify zero on this channel, which
shows only that their releases did not exceed the maximum, not that their ranges were declared."""

NEW[42] = r"""Figure~\ref{fig:w15} shows the bound at every $\varepsilon$. In every cell it falls to zero by
$\varepsilon = \WfifteenZeroEps{}$. This is a limit of the run count, not of the leak: with
\WfifteenMinExcluded{} or more excluded runs and at most one positive, the Clopper--Pearson upper
bound $U_0$ is still as large as \WfifteenMaxUZero{}, and $e^{\varepsilon}U_0$ overtakes $L_1$ once
$\varepsilon$ reaches a few units. More runs would extend the curves."""
