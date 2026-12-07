NEW = {}

NEW[50] = r"""\emph{Versions.} A finding about one version says little about a library's users, who install many
versions. We downloaded every release of the four libraries from the Python Package Index and,
without running it, searched each one's source for the code that builds a category list from the
data, using signatures fixed in advance (Figure~\ref{fig:w17}; per-library counts in
Table~\ref{tab:w17}, Appendix~\ref{app:tables}). We predicted that the code would be present in
every release that has the module, and this held for three libraries: DataSynthesizer since its
first release in June 2020, synthcity's PrivBayes since its first release in January 2023, and both
dpmm code paths in every release. It did not hold for smartnoise-synth. There the code is absent from
every 0.2 release and present in every release from 0.3.0, published in October 2022, onwards,
including the four releases published after the 2024 disclosure by Annamalai
et al.~\cite{annamalai2024theory}. DataSynthesizer has published no release since 0.1.13 in October
2023, so for it ``still present'' only means that no new release exists. A static match shows that
the code is present, not that a given version leaks when it is run."""

NEW[51] = r"""\IfFileExists{tables/numbers_w18.tex}{
\emph{Every installable generator.} The libraries above were chosen because earlier work had
examined them. To measure the whole population instead, we scanned every open-source Python DP
tabular generator that we could install from the Python Package Index: the remaining
smartnoise-synth synthesizers, synthcity's AIM and GANs, dpmm's AIM and PrivBayes, dpart's three
engines and mostlyai-engine's DP mode. Each was taken at its newest version on its default call,
with one exception found afterwards: mostlyai-engine was installed at 2.4.0 although 2.7.4 had been
published. We have not run 2.7.4, but its source contains the same rare-category code described
below. Before running any of them, we read each one's source and recorded a static verdict: does it
take a categorical column's list from the data when the user declares none? Each generator was then
run through the protocol of Section~\ref{sec:delta} on the planted table (Figure~\ref{fig:w18};
static verdicts and run counts in Table~\ref{tab:w18}, Appendix~\ref{app:tables}). We also ran the
oldest installable version of each of the four libraries of Section~\ref{sec:delta}, with every
dependency resolved as of that version's release date."""

NEW[52] = r"""\WeighteenCertifying{} of \WeighteenTested{} tested generators certify $\delta_{\mathrm{LB}}(1) >
10^{-3}$, and the prediction that at least one generator outside the main study would certify held.
The prediction that the static verdict decides the result \WeighteenEOne{}: the two agree for
\WeighteenEOneAgree{} of \WeighteenEOneScored{} generators with a definite verdict. Both
disagreements matter to a user. mostlyai-engine's ARGN, whose source we read as protecting rare
categories, certifies a positive bound. smartnoise-synth's \texttt{pacsynth}, whose source we read
as deriving its list, certifies zero, because the planted value never appeared in its releases. A
static reading can therefore miss a path, and it can also flag one that the default call never
reaches."""

NEW[53] = r"""\IfFileExists{tables/numbers_w23.tex}{
\textbf{Why mostlyai-engine releases a one-record category.} An exploratory diagnostic, written down
before it ran, refitted \WtwentythreeFits{} of the scan's runs whose canary was included, under four
settings of the library's rare-value protection, and recorded whether the token was in the fitted
model's category list. It reproduced the scan (\WtwentythreeDefaultSeen{} of \WtwentythreeFits{}
releases contain the token on the default call), and in every release that contained the token, the
token was also in the category list (\WtwentythreeNotInCodes{} exceptions). The path is the
protection itself. It keeps a category when its count plus Laplace noise reaches five, but it only
considers categories present in the data, and it divides its budget equally over the table's
\WtwentythreeColumns{} columns plus one, so each column is filtered at
$\varepsilon/\WtwentythreeSplits{}$. A count of one then passes with probability
$\frac{1}{2}e^{-4\varepsilon/\WtwentythreeSplits{}} = \WtwentythreeImpliedDefault{}$ at
$\varepsilon = 1$, whereas an absent value never can. This is a data-derived list once again, now
inside a DP selection whose threshold is too low for its noise. The other settings agree. With a
protection budget ten times larger, the token appeared in \WtwentythreeStrictSeen{} releases; with a
budget of $0.25$ it appeared in \WtwentythreeLooseSeen{} (implied rate \WtwentythreeImpliedLoose{});
and with the protection turned off it appeared in \WtwentythreeOffSeen{}. We did not trace why
\texttt{pacsynth} certifies zero.
}{We did not trace either case further.} For the oldest versions, the prediction that they certify as
the current ones do \WseventeenVTwo{}, in \WseventeenHeld{} of \WseventeenTested{} tested. Four cells
did not reach the run threshold and are not scored: smartnoise-synth \texttt{mwem} and synthcity's
AIM, whose fits exceeded the thirty-minute limit, synthcity's DP-GAN, which reached the four-hour
cap, and synthcity 0.1.1."""

NEW[54] = r"""\textbf{In dpmm, yes; in DataSynthesizer, no; and on smartnoise-synth's default path there is nothing
to declare.} Our first prediction, that declaring a domain stops the copying in every library,
failed on the planted pair (Appendix~\ref{app:screen}). smartnoise-synth's label transformer accepts
no category list, so its default path offers nothing to declare."""

NEW[55] = r"""\IfFileExists{tables/numbers_w20.tex}{
We then reran the two libraries that do accept a category list, dpmm \texttt{mst} and
DataSynthesizer in correlated mode, with every column's domain declared from public information. We
used the protocol of Section~\ref{sec:delta} with seeds and canaries unchanged and 100 runs per cell
at the stated $\varepsilon = 1$ (\WtwentyCells{} cells, Table~\ref{tab:w20}). The declared lists
contain every canary token, whether or not the canary is included. In dpmm the leak disappears:
included and excluded canaries appear at similar rates, and the certified bound is zero. In
DataSynthesizer it does not. Excluded canaries never appeared, even though they were on the declared
list, and the bound is $\delta \ge \WtwentyMinDelta{}$ to $\WtwentyMaxDelta{}$ at the stated
$\varepsilon = 1$. The prediction that the bound would be zero held in \WtwentyROneHeld{} of
\WtwentyROneTested{} cells, the prediction that the attack's advantage would be small held in
\WtwentyRTwoHeld{} of \WtwentyRTwoTested{}, and the prediction that declaring the domain would remove
a certified part of the advantage held in \WtwentyRThreeHeld{} of \WtwentyRThreeTested{} libraries,
dpmm. DataSynthesizer's leak therefore does not come only from reading the domain, and declaring the
domain is not a sufficient remedy there; this study does not establish what else causes it. One
harness defect was fixed under a recorded amendment before its rerun. The Texas table's categorical
column holds digit codes, which DataSynthesizer cast to integers together with the canary token, so
every run failed. A one-to-one prefix on the category names fixed this, and the
\WtwentyAOneSuperseded{} failed records were superseded."""

NEW[56] = r"""For smartnoise-synth, we wrote a small subclass of its label transformer that takes its category list
at construction and ignores the data, and reran \texttt{mst} and \texttt{aim} with public category
lists and public numeric ranges. Both (\RepairNotDetected{} of \RepairCells{}) are scored ``not
detected'' on the planted pair: own and decoy names appear at comparable rates, and
\RepairOwnAmountHits{} planted amounts are released (Table~\ref{tab:repair},
Appendix~\ref{app:tables}). The transformer is a demonstration, not an accepted patch, and a negative
result is not a proof of privacy."""

NEW[57] = r"""\IfFileExists{tables/numbers_w26.tex}{
\textbf{A category list that is private by proof closes the channel, at a cost confined to the
rare column.} Declaring a domain needs a public list, and many columns do not have one. For those
columns we put the list of Proposition~\ref{prop:dplist} in front of the library, with
$\varepsilon_d=0.1$ and $\delta_d=10^{-6}$ (so $\tau\approx\WtwentysixTau{}$) and the library at
$\varepsilon_m=0.9$, and reran the natural-target study of Section~\ref{sec:natural} on the same
runs, preregistered (Table~\ref{tab:w26}, Appendix~\ref{app:tables}). Every cell covered by the
proposition certifies zero (\WtwentysixFOneHeld{} of \WtwentysixFOneTested{}), and no one-person
value appeared in any of their \WtwentysixRunsProved{} releases (\WtwentysixFTwoHeld{} of
\WtwentysixFTwoTested{} cells). mostlyai-engine offers no way to declare a list, so we only recoded
its input; its one-patient diagnosis then appeared in \WtwentysixMostlySeen{} of
\WtwentysixMostlyIncl{} runs, compared with \WtwentyfiveMostlySeen{} without this step. The cost is
confined to the column the list protects (Table~\ref{tab:w26util}). On the other columns, the
distance between release and base changes by at most \WtwentysixMaxDiff{}, so the third prediction
\WtwentysixFThree{}. On the target column, the cost depends on the table. For diagnoses, where each
of the \WtwentysixDiabCodes{} public codes spreads noise over a 2,000-row table, the private list at
$\varepsilon_d=0.5$ is as close to the base as the full public list (\WtwentysixDiabDpHalf{} against
\WtwentysixDiabPub{}); at the preregistered $\varepsilon_d=0.1$ it recodes
\WtwentysixDiabRecodedTenth\,\% of diagnoses and the distance rises to \WtwentysixDiabDpTenth{}. For
industry codes it costs more: \WtwentysixNistDpMin{}--\WtwentysixNistDpMax{}, against
\WtwentysixNistPubMin{}--\WtwentysixNistPubMax{} with the public list."""
