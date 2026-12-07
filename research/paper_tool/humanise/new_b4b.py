NEW = {}

NEW[67] = r"""The planted table is synthetic: its planted amounts, names and extremes are invented. The three real
tables are public research datasets, and every canary inserted into them is a fresh token that
belongs to no one. The natural-target study uses values that real people hold in those public
datasets, but it reports only counts and certified bounds, never a value or a row. The NIST archive
is published for exactly this kind of analysis, and the one-person industry codes are reported only
as counts, so this paper discloses no individual's value."""

NEW[68] = r"""The behaviour was first reported to the maintainers of smartnoise-synth, DataSynthesizer and
synthcity by Annamalai et al.\ in February 2024~\cite{annamalai2024theory}. On 13 November 2026,
before submitting, we reported our measurements to the maintainers of smartnoise-synth, dpmm,
DataSynthesizer and synthcity and to the archive's curators. The smartnoise-synth maintainers replied
the same day and invited a public issue, which we filed (opendp/smartnoise-sdk issue 647), together
with a pull request implementing the repair of Section~\ref{sec:repair} (pull request 648). The pull
request was later closed without being merged, and no fix had been released at the time of writing.
The archive's curators replied that their investigation reproduced the behaviour we described. The
synthcity and DataSynthesizer reports were filed through the projects' private vulnerability
channels and the dpmm report by email; none of these had received a reply at the time of writing.
The mostlyai-engine result and its configuration defect were found after these reports. We reported
both, with the cause, to the company's support address on 21 November 2026, because the project
publishes no security policy or private advisory channel and the address in its package metadata
does not accept mail. Our aim is to help maintainers and users close a channel that the guarantee
does not cover, not to criticise the maintainers, several of whom document the risk.
%% TODO TEAM: before submitting, (1) check for replies since 13 Nov and update the sentence above;
%% (2) mostlyai-engine: dev@mostly.ai bounced; the combined report went to support@mostly.ai on
%%     21 Nov 2026 (confirmed by the first author 22 Nov). Add any reply.
%% (3) the artifact on Zenodo is already public."""

NEW[69] = r"""A differential privacy guarantee covers a mechanism, not a category list read from the data before
the mechanism runs, and the open-source Python libraries that release DP synthetic tables read that
list on their default paths. A structural zero turns the consequence into certified numbers with
only black-box access. In preregistered studies on one synthetic and three real tables, every tested
configuration with a data-derived list certifies $\delta \ge \WfifteenMinLB{}$ at a stated
$\varepsilon = 1$, more than four orders of magnitude above the libraries' own defaults, while every
control certifies zero. \WeighteenCertifying{} of \WeighteenTested{} tested generators that we could
install certify it, the code has shipped in releases published after its first disclosure, and the
leak is visible, and certifiable, in DP releases that are already public. It reaches real people:
with nothing planted, a diagnosis or industry code held by one person is released when that person
is in the input and never otherwise. Suppressing rare values only moves the structural zero to the
threshold's boundary. A list chosen by a noisy threshold that meets
$\tau\ge 1+\ln(1/(2\delta))/\varepsilon$ is private by proof, and it closed the leak in every cell
tested at a cost confined to the column it protects; declaring the domain from public information
removed the leak in dpmm but not in DataSynthesizer. Data holders should declare every domain or
choose it privately, verify the pipeline rather than trust the mechanism's proof, and gate releases
on a test of this kind. Future work should explain why one generator that derives its list never
releases the planted value, find the remaining cause of DataSynthesizer's leak, extend the certified
bound to numeric ranges and release sizes on real tables, and repeat more cells at the scale of the
large cell, so that every configuration is certified at low false-positive rates."""

NEW[70] = r"""\textbf{On the default path of every library we could run, one-run auditing certifies an
$\varepsilon$ above the stated budget, limited by the number of guesses rather than by the leak.}
A first audit used \CertRuns{} runs of \CertK{} guesses (ceiling \CertCeiling{}). A confirmatory
audit then repeated smartnoise-synth \texttt{mst} on fresh canaries, with \WnMstRuns{} runs of
\WnK{} guesses (Table~\ref{tab:certified}). All \WnMstGuesses{} guesses were correct, certifying
\WnMst{}. On the public NIST excerpt, with canaries in its income column, \WnRealCorrect{} of
\WnRealGuesses{} were correct, certifying \WnReal{}. Both equal their ceilings, so the true
$\varepsilon$ may be far larger. Across the two cells, \WnExcludedSeen{} of \WnExcluded{} excluded
canaries appeared. dpmm \texttt{mst} and smartnoise-synth \texttt{aim}, each audited once, certify
\CertDpmmMst{} and \CertSnAim{}. An intermediate experiment that asked for more guesses per run
failed two predictions (\WmMst{}), because runs with fewer canaries than guesses count as wrong,
although none of \WmExcluded{} excluded canaries appeared; the confirmatory design was fixed after
it."""

NEW[71] = r"""The first audit's prediction that every default configuration certifies above 1 did not hold.
synthcity \texttt{privbayes} ran out of memory in \CertPrivbayesFailed{} of \CertRuns{} runs on our
16\,GB machine, each counted as wrong (\CertPrivbayes{}), and DataSynthesizer certified
\CertDataSynth{}. DataSynthesizer's source explains the second result: it treats a text column as
categorical only up to 20 distinct values, our canaries pushed the column past that limit, and from
then on it emits random strings. A preregistered follow-up used \WnSmallNames{} name canaries per run
and, for DataSynthesizer, a table without the text code on which it crashes. It certifies \WnDs{}
for DataSynthesizer and \WnSc{} for synthcity (\WnScFailed{} of \WnSmallRuns{} runs still ran out of
memory). A canary design must suit the library under audit."""

NEW[72] = r"""DPSynth will not run without a declared domain, and its documentation warns that reading categories
from private data is not differentially private. On that documented path its default mechanism
certifies \WoDeclared{}. Given a category list read from the input, the same mechanism certifies
\WoDerived{}, with \WoDerivedSeenExcluded{} of \WoDerivedExcluded{} excluded canaries appearing. The
leak follows the source of the domain, not the library or the algorithm. The two correct reference
mechanisms certify at most \WnCorrectMax{}, while their excluded canaries appear more than a
thousand times. On the same \WnMstRuns{} releases that certify \WnMst{}, a standard nearest-record
membership attack, which guesses the \WnK{} canary rows closest to a released row, was right
\WnNearPlantedCorrect{} times in \WnMstGuesses{} and certifies \WnNearPlanted{}. The leak is
invisible to an attack on whole records and obvious to one on rare values."""

NEW[73] = r"""The planted pair of Section~\ref{sec:tool} screens a library's default path for copied value sets.
Its results support the certified bounds of the main text, but those bounds do not depend on them."""

NEW[74] = r"""\emph{Defaults.} We ran \CellsTotal{} configurations across four libraries at $\varepsilon = 1$ on
the planted pair, six releases each (Table~\ref{tab:defaults}). Of the \CellsRan{} that ran,
\CellsCopying{} released values planted in their own input and \CellsMixed{} were mixed, and values
planted only in the other table appeared \DecoyHitsDefault{} times. Two libraries warn the user.
dpmm prints \texttt{PrivacyLeakage: No categorical domain provided for Column \{col\} - will be
imputed}, and smartnoise-synth warns that a column ``appears to be unbounded categorical data and
may risk privacy leaks'', but only when most of its values are distinct; both then carry on.
DataSynthesizer takes the input's distinct values without any warning, and we found no
documentation of the behaviour in synthcity. \PredictionsGHeld{} of \PredictionsGTotal{} predictions
held; the failure is reported in Section~\ref{sec:repair}.
%%   dpmm 0.1.9 dpmm/processing/table_binner.py:145; smartnoise-synth 1.0.8
%%   snsynth/transform/type_map.py:191; DataSynthesizer 0.1.13 datatypes/AbstractAttribute.py:34-49."""

NEW[75] = r"""\emph{An archive audit.} The measurement code is also offered as a service that takes a release and a
declared schema and returns a verdict. We ran it on \CrcReleases{} releases from the NIST
Collaborative Research Cycle archive~\cite{nistcrc}, which applies many deidentification algorithms
to public community data excerpts~\cite{sen2023diverse} and whose curators have measured privacy
empirically across it~\cite{task2024fcsm}. This is an agreement test rather than an independent
confirmation, because the service shares its measurement code with the archive audit it is compared
against. It answered \CrcAnswered{} of \CrcReleases{} releases, and flagged
\CrcIncomeCopyingFlagged{} of the \CrcIncomeCopying{} releases known to copy the private income
value set and \CrcIncomeCleanFlagged{} of the \CrcIncomeClean{} known to be clean
(Table~\ref{tab:crc}, Appendix~\ref{app:tables}). \CrcPredictionsHeld{} of \CrcPredictionsTotal{}
predictions held. \CrcRefused{} release exceeded the service's row limit and was refused. Of
\CrcControl{} positive controls made by copying a verbatim subsample of the private table, only
\CrcControlFlagged{} were flagged: the test detects copied value \emph{sets}, not copied
\emph{records}."""
