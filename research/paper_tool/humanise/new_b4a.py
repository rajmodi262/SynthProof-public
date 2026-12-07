NEW = {}

NEW[58] = r"""  \item The leak is visible in DP releases that are already public, and it can be certified from them
    without rerunning anything (Section~\ref{sec:published}).
  \item It reaches real people. With nothing planted, a diagnosis or industry code held by one person
    is released when that person is in the input and never otherwise, certifying
    $\delta \ge \WtwentyfiveMostly{}$ to $\WtwentyfiveMstMax{}$ at a stated $\varepsilon = 1$
    (Section~\ref{sec:natural}).
  \item Reading a categorical column's list from the data before the mechanism runs makes the stated
    guarantee false for rare values, by a certifiable margin of \WfifteenMinLB{} or more at a stated
    $\varepsilon = 1$, on synthetic and real tables alike. For generators that sample their release
    row by row, no privacy budget closes it (Sections~\ref{sec:bounds} and~\ref{sec:delta}).
  \item This behaviour is the default almost everywhere we looked. \WeighteenCertifying{} of
    \WeighteenTested{} tested open-source Python DP tabular generators certify it at every budget
    tested, and the code is in every release of three of the four libraries examined and in every
    smartnoise-synth release since 0.3.0, including releases published after it was reported
    (Section~\ref{sec:prevalence}).
  \item Reading the source does not always predict it. One generator built to protect rare categories
    still certifies a leak, because its DP filter selects only among categories present in the data
    and uses a threshold too low for its noise, while one that derives its list does not
    (Section~\ref{sec:prevalence}).
  \item Declaring the domain from public information is necessary, but in one of the two libraries
    tested it is not sufficient. Where no public list exists, a list that is private by proof closed
    the leak in every cell tested, at a cost confined to the protected column. Suppressing rare
    values without noise does not close it, because it only moves the structural zero
    (Sections~\ref{sec:suppression} and~\ref{sec:repair}).
  \item An $\varepsilon$ audit of the same leak is capped by its number of guesses, so a certified
    $\delta$ is the more informative number (Appendix~\ref{sec:certified})."""

NEW[59] = r"""\textbf{Why the default persists.} A list read from the data lets a library run on any table without
configuration, and the user who chooses the default is not the person whose rare value gets
released. The cost of that convenience falls on the people in the data. The remedy is for a pipeline
to refuse to run without a declared domain, or to derive the domain under a privacy budget of its
own~\cite{ganev2025domain}. Until libraries do so, the steps below fall to the user."""

NEW[60] = r"""\textbf{Declare every categorical domain from public information, and check that the library uses
it.} Most libraries offer a way to supply the lists. dpmm takes a \texttt{domain} argument to
\texttt{fit}, and DataSynthesizer takes a categorical domain file and numeric ranges. DPSynth
requires a domain and documents an open-set attribute for unknown categories, and smartnoise-synth
accepts a user-built table transformer whose category lists are fixed in advance. Declaring is
necessary but not always sufficient (Section~\ref{sec:repair}). We found no public-domain argument in
synthcity's PrivBayes plugin; there, the available precaution is to map categorical columns to a
public code list before fitting."""

NEW[61] = r"""\textbf{Where no public list exists, choose the list privately, and check the threshold.} The list of
Proposition~\ref{prop:dplist} takes a few lines of code in front of any library's declared-list path,
and it closed the leak in every cell we tested (Section~\ref{sec:repair}). Its one parameter is the
threshold. A library or a team that filters rare categories with noise should check that
$\tau \ge 1+\ln(1/(2\delta))/\varepsilon$ for the budget that each column actually receives.
Suppressing categories below a fixed count, however high, is no substitute
(Proposition~\ref{prop:boundary})."""

NEW[62] = r"""\textbf{Do not treat a warning as a safeguard.} dpmm warns that a domain ``will be imputed'', and
dpart raises a privacy-leak warning when no category list is given, yet both then carry on with the
list read from the data. For dpmm we measured the result; for dpart we read it in the source. A
warning only helps if the pipeline fails on it."""

NEW[63] = r"""\textbf{Test the pipeline, not only the mechanism.} The \texttt{witness} command of
\textsc{plantedbench} runs any generator as a black box and exits with an error when the certified
bound exceeds the stated $\delta$. A library maintainer can therefore run it in continuous
integration, so that a regression in domain handling fails the build. Each of its default 200 runs is
one fit of the generator, which took seconds for most configurations tested here and up to the
thirty-minute limit for a few, so a small test table is the practical choice."""

NEW[64] = r"""\textbf{Audit what is already published.} An archive curator or an outside auditor who holds a
release and its source table can apply the release-only bound without running anything. A positive
bound on a column whose released values are all values of the source is evidence that the release's
guarantee does not cover that column."""

NEW[65] = r"""Declaring the category lists closes only this channel. Numeric bounds and the number of rows can
also be read from the data, and they need public values of their own."""

NEW[66] = r"""The certified $\delta$ holds for tables of 2,000 rows and for the library versions tested.
\WfifteenNotTested{} cells of the main study could not be tested within the preregistered time
limits, and with 200 runs per cell its curves reach zero at moderate $\varepsilon$; only one cell
was repeated with enough runs to extend its curve and to certify the attack at a low false-positive
rate. The study measures one categorical canary per run, so it says nothing about leaks that need
several records to show. The release-only bound is weak by construction: one release certifies at
most \RbSingleMax{}, pooling needs independent releases of the same configuration, and its premise
is traced in the source for some configurations and only assumed for others. The certified
$\varepsilon$ is capped by its number of guesses, was tested on one synthetic base table and one
real excerpt, and needs a canary design that suits the library; two libraries certified above their
budget only with fewer canaries. The planted pair uses a single table shape, in which \PlantedRows{}
of \TableRows{} rows are planted. It detects copied value sets, not a few copied records, and its
domain-given rule treats hits as independent and ignores $\delta$, so it is a screening test rather
than a bound. The static version check shows where the code is, not that every version leaks when
run, and the scan's static verdicts disagreed with the measurement for two generators. The repair
study covers two libraries on two tables each and does not explain why DataSynthesizer still leaks
with a declared domain. The natural-target study shows that one-person values in a table are
released when present, not how often users' own tables contain them; it ran mostlyai-engine on one
table only, and its private-list counterpart measured utility with one generator. Finally, defaults
change, and each result holds for the versions named."""
