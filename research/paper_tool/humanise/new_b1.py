NEW = {}

NEW[1] = r"""A differentially private (DP) synthetic data generator can satisfy its stated guarantee and still
release a value held by only one person in its input. This happens because the list of values a
column may take is read from that input before the mechanism runs. Library maintainers have been
told about the channel, yet it remains on their default paths. Unlike earlier audits, we certify it
with black-box access alone. A value held by no other record can only appear in a release if its
record was included, so its appearance gives a lower bound on $\delta$ at every $\varepsilon$ at
once; the same structural zero also gives a weaker bound from a published release alone.
Suppressing rare values merely shifts this zero, whereas a noisy threshold set by a one-line rule
removes it. Our open-source tool, \textsc{plantedbench}, applies the audit in preregistered studies
to every installable open-source Python DP tabular generator, to real hospital and census tables and
to a public archive of DP releases. With nothing planted, diagnoses and industry codes held by one
person are released when that person is in the input and never otherwise. This certifies $\delta$
up to $\WtwentyfiveMstMax{}$ at a stated $\varepsilon = 1$, against a configured $\delta$ of at most
$10^{-5}$, while every control certifies zero. A category list that is private by proof closed the
leak in every cell we tested. We disclosed the findings to the maintainers."""

NEW[2] = r"""A differential privacy guarantee~\cite{dwork2006calibrating} is a statement about a mechanism: it
limits how far the output distribution can move when one record changes. A synthetic data pipeline,
however, is more than its mechanism. Before any noise is added, it has to decide which values each
column may take, and for a categorical column the simplest way to learn that list is to read the
data. The privacy accounting never sees this step. The mechanism then samples, faithfully and at the
stated $\varepsilon$, from a category list supplied by the private table. If a value on that list
belongs to one person, its appearance in the release reveals something about that person that the
guarantee never covered."""

NEW[3] = r"""Suppose a hospital publishes a synthetic copy of its discharge records under a stated
$\varepsilon = 1$, so that researchers can study them without seeing any patient. One patient is the
only one in the records with a rare diagnosis code. If the library takes the list of codes from the
records, that code can appear in the release. Anyone who sees it then learns that a patient with
that diagnosis was treated at the hospital, and anyone who already knows that a neighbour has the
condition learns that the neighbour was a patient. The stated budget plays no part here: in the
libraries we measured, changing it by more than two orders of magnitude does not stop the copying
(Section~\ref{sec:prevalence})."""

NEW[4] = r"""The problem is known, and this paper does not claim to have discovered it. Stadler et
al.~\cite{stadler2022groundhog} showed that synthetic data does not by itself protect outliers.
Annamalai et al.~\cite{annamalai2024theory} found differential privacy violations in four of six
synthetic data implementations, caused by metadata learned directly from the input. These included
smartnoise-synth's MST~\cite{mckenna2021mst}, DataSynthesizer's~\cite{ping2017datasynthesizer}
PrivBayes~\cite{zhang2017privbayes} and synthcity's~\cite{qian2023synthcity} DPWGAN, and the
authors reported them to the maintainers in February 2024. Ganev et al.~\cite{ganev2025domain}
showed that extracting the data domain from the input, which they describe as common practice,
breaks end-to-end DP and exposes outliers to membership inference. Cebere et
al.~\cite{cebere2026greybox} report domains or label sets inferred from private data in dpmm and
Diffprivlib. Despite all this, smartnoise-synth has published four releases since that disclosure,
from 1.0.4 in July 2024 to 1.0.8 in April 2026, and each one still contains the code that builds
the category list from the data (Section~\ref{sec:prevalence})."""

NEW[5] = r"""What these results do not give a data publisher, a library maintainer or an auditor is a certified
number obtained from releases alone. Grey-box auditing requires the library's internal
state~\cite{cebere2026greybox}. Distinguishing games train the generator many times with and without
a target record~\cite{annamalai2024theory,ganev2025domain}, and tight audits of MST and
AIM~\cite{mckenna2022aim} train ten thousand models with domain handling
disabled~\cite{ganev2026tight}. Amin et al.~\cite{amin2026phantoms} audit synthetic data from its
output with one-run auditing~\cite{steinke2023onerun}, using naturally occurring rare values, on
DP-SGD~\cite{abadi2016deep} fine-tuning of a language model. We found no output-only audit of DP
tabular synthesizers that turns a data-derived category list into a certified bound, measures it
across the libraries practitioners actually install, or applies it to releases that are already
public. Table~\ref{tab:compare} compares these approaches."""

NEW[6] = r"""This paper supplies that measurement. Weak access is enough because of how the leak is structured.
A value that appears in no record of the input cannot appear in the output of a generator whose
category list is read from that input. If it does appear, that is close to certain evidence that
the record holding it was included. One such structural zero yields a lower bound on $\delta$ at
every $\varepsilon$ at once, and no amount of noise in the mechanism can lower it. Our
contributions are as follows.
\begin{itemize}
  \item We give two certified lower bounds on $\delta$ that need no access to a library's code. The
    first comes from black-box runs with randomly included canaries; the second comes from a
    published release and its source table alone. We also show why it is a certificate on
    $\delta$, not on $\varepsilon$, that refutes a claim at its stated budget
    (Sections~\ref{sec:bounds}, \ref{sec:releasebound} and~\ref{sec:epsmethod}).
  \item We show that no privacy budget closes the channel for generators that sample their release
    row by row. Suppressing rare values only moves the structural zero to the threshold's boundary,
    whereas a noisy threshold meeting $\tau \ge 1+\ln(1/(2\delta))/\varepsilon$ does remove it, and
    this rule can be checked from a library's parameters alone (Section~\ref{sec:suppression}).
  \item We release \textsc{plantedbench}, an open-source auditor that implements both bounds, a
    one-run $\varepsilon$ audit, and a planted table pair in which each table carries the other's
    negative control. We validate it against reference generators whose answers are known
    (Sections~\ref{sec:tool} and~\ref{sec:validation}).
  \item We measure the leak in preregistered studies, starting from evidence nobody planted.
    \WsixWithCode{} of \WsixDpReleases{} DP releases in a public NIST archive emit industry codes
    held by one person in their source. On real hospital and census tables, the default paths
    release a diagnosis or industry code held by one person when, and only when, that person is in
    the input, certifying $\delta \ge \WtwentyfiveMostly{}$ to $\WtwentyfiveMstMax{}$ at a stated
    $\varepsilon = 1$ against a configured $\delta$ of at most $10^{-5}$. \WeighteenCertifying{} of
    \WeighteenTested{} tested open-source Python DP tabular generators certify the leak, and the
    code has shipped in releases published after its first disclosure. A category list that is
    private by proof closes the leak, at a cost confined to the protected column
    (Section~\ref{sec:results}).
\end{itemize}
No part of the tool can show that a release is private. Every number it reports is a lower bound,
and a negative result only means that a leak of this shape was not found."""

NEW[7] = r"""The rest of the paper is organised as follows. Section~\ref{sec:background} covers background and
related work. Section~\ref{sec:method} sets out the threat model, the certified bounds and the tool.
Section~\ref{sec:setup} describes the libraries, tables and preregistration, and how we validated
the tool. Section~\ref{sec:results} reports the results, one question per subsection, moving from
releases already published to the remedy. Appendix~\ref{sec:certified} reports the $\varepsilon$
audit and Appendix~\ref{app:screen} the screening results of the planted pair.
Section~\ref{sec:discussion} gives guidance for practitioners, the limitations, and the ethics and
disclosure of this work, and Section~\ref{sec:conclusion} concludes."""

NEW[8] = r"""\textbf{Differential privacy and data-derived domains.} A randomised algorithm is
$(\varepsilon,\delta)$-differentially private if adding or removing one record changes the
probability of any output event by at most a factor $e^{\varepsilon}$ plus
$\delta$~\cite{dwork2006calibrating,dwork2014algorithmic}. Marginal-based synthesizers such as
MST~\cite{mckenna2021mst} and AIM~\cite{mckenna2022aim} fit a graphical model to noisy
marginals~\cite{mckenna2019pgm} and account under zero-concentrated DP~\cite{bun2016concentrated}.
PrivBayes~\cite{zhang2017privbayes} builds a noisy Bayesian network, and GAN-based generators train
with noisy gradients~\cite{xie2018dpgan,abadi2016deep}. All of them work over a domain, the set of
values each column may take, and the guarantee assumes that this domain is fixed independently of
the data. Ganev et al.~\cite{ganev2025domain} compare provided, extracted and DP-extracted numeric
domains for PrivBayes and MST under a shadow-model attack~\cite{stadler2022groundhog}, and recommend
a provided domain wherever one exists. Ganev et al.~\cite{ganev2026endtoend} develop tight
end-to-end accounting for pipelines whose preprocessing is itself private. Our subject is the
preprocessing that libraries do without any privacy mechanism, so the two lines of work are
complementary."""

NEW[9] = r"""\textbf{Auditing synthetic data implementations.} Annamalai et al.~\cite{annamalai2024theory}
audit six DP synthetic data implementations with membership distinguishing games over worst-case
datasets, training the generator many times with and without a target record. Like ours, their
attacks see only synthetic data, but they carry no built-in control. TAPAS~\cite{houssiau2022tapas}
is a toolbox of adversarial privacy attacks on synthetic data, and attribute inference by linear
reconstruction~\cite{annamalai2024linear} is another attack on the same releases; both estimate
attack success rather than certify a parameter. Cebere et al.~\cite{cebere2026greybox} audit
open-source DP libraries with a grey-box method that needs the algorithm's internal state and
control of its random number generator. In exchange, it pinpoints the call where a violation
occurs, which an output-only test cannot do. They do not examine smartnoise-synth's handling of
categorical columns, or DataSynthesizer. Systematic evaluations compare DP synthesizers across
mechanisms and budgets~\cite{tao2021benchmarking,ganev2024graphical,du2024systematic}, and the
developers and analysts who use DP libraries report that they trust, rather than check, that the
guarantee holds~\cite{song2024trust}."""

NEW[10] = r"""\textbf{Auditing differential privacy.} Membership inference~\cite{shokri2017membership,carlini2021lira}
and canary exposure~\cite{carlini2018secret} are the standard empirical tests of what a trained
model reveals. Auditing DP with them began with DP-SGD~\cite{jagielski2020auditing} and became
tight with two training runs~\cite{nasr2023tight}. Against generative models, membership inference
was first shown by LOGAN~\cite{hayes2019logan}, organised into a taxonomy by
GAN-Leaks~\cite{chen2020ganleaks} and sharpened by detecting local
overfitting~\cite{vanbreugel2023domias}; Synth-MIA~\cite{ward2025synthmia} packages such attacks for
tabular synthesizers. One-run auditing~\cite{steinke2023onerun} certifies a lower bound on
$\varepsilon$ from a single run by randomising the inclusion of many canaries, and Amin et
al.~\cite{amin2026phantoms} carry it over to synthetic data audited from its output. Ganev et
al.~\cite{ganev2026tight} obtain tight audits of MST and AIM with domain handling disabled, the
opposite design choice to ours. Dorseuil et al.~\cite{dorseuil2026selection} show that choosing the
decision threshold, or the number of guesses in a one-run audit, after seeing the scores invalidates
the reported bound. Golob et al.~\cite{golob2026sok} systematise reconstruction attacks on synthetic
tabular data, including attacks on the archive we use in Section~\ref{sec:published}."""

NEW[11] = r"""\textbf{Leakage the formal model does not anticipate.} A recurring finding in applied privacy is that
a guarantee holds for the model it was proved in, while the data leak through something that model
left out. Jiang et al.~\cite{jiang2025correlation} show that correlations between attributes let a
reconstruction attack strip away part of the noise of single-attribute DP.
Lumbut and Ponnoprat~\cite{lumbut2025dimred} measure what an informed adversary can reconstruct from
the outputs of dimensionality reduction, and Ma et al.~\cite{ma2023trajectory} synthesise trajectory
data under DP, where what the generator is allowed to read decides what the guarantee covers.
Closest to us in method, He et al.~\cite{he2019android} measure the privacy leakage of third-party
libraries embedded in Android apps, a setting in which the developer who relies on a library does
not control what it does with the data. We take the same view of DP synthesizers: users trust a
library's default path, and we measure what that path releases."""

NEW[12] = r"""\textbf{Testing DP implementations.} Implementation bugs can break a correct mechanism, from
floating-point artefacts~\cite{mironov2012significance} to errors exposed by statistical
testing~\cite{ding2018detecting} and auditing~\cite{tramer2022debugging}. Divergence-based
auditors~\cite{bichsel2021dpsniper,lokna2023group,kong2023dpauditorium} compare a mechanism's output
distributions on neighbouring inputs. They test the mechanism; we test which values a whole pipeline
emits, including the steps that run before the mechanism. On the reporting side, Dibia et
al.~\cite{dibia2026standard} propose an expert-informed privacy label for DP releases, in the
tradition of datasheets for datasets~\cite{gebru2021datasheets}. A certified lower bound of the kind
reported here is one quantity such a label could carry."""

NEW[13] = r"""The \emph{data holder} runs a generator $M$ on a private table $D$ and publishes the release $M(D)$,
which is stated to be $(\varepsilon,\delta)$-DP. The \emph{auditor} wants to check that statement.
We consider two levels of access, both weaker than in prior audits of the same libraries. With
\emph{black-box access}, the auditor can run $M$ on tables of its choosing and read the output, but
sees no source code, internal state or random seed. This is the access a data publisher has when
testing a library before using it, a maintainer has when testing it in continuous integration, and
anyone has when testing a hosted service. With \emph{release-only access}, the auditor holds a
published release and its source table and runs nothing, which is the position of anyone studying
an archive of releases after the fact."""

NEW[14] = r"""Every number in this paper is a lower bound on $\varepsilon$ or on $\delta$ that holds with
confidence $1-\alpha$ for the inputs, versions and settings tested. A bound above the stated value
shows that the stated guarantee does not hold for that pipeline; a bound at or below it says nothing
about privacy. The auditor does not estimate the true parameters, does not identify the line of code
responsible, and does not test privacy against other attacks. The channel it measures is the one the
guarantee does not cover: values that the pipeline emits because a step before the mechanism read
them from the data."""

NEW[15] = r"""Like the audited libraries, we use add/remove neighbours. Proofs are given in Appendix~\ref{app:proofs}."""

NEW[16] = r"""Whether a library has a data-derived list depends on its code, and we establish it from the source
for every library we name (Section~\ref{sec:prevalence}). The first statement follows directly from
the definition~\cite{dwork2014algorithmic}; we use it and do not claim it as ours."""

NEW[17] = r"""A canary value $t$ that appears in no other record is exactly such an event: with a data-derived
list, $M(D)$ cannot emit $t$ when the canary's record is absent. Proposition~\ref{prop:witness}
needs the exact probability, which an auditor cannot observe, so the next statement replaces it with
counts from independent runs."""

NEW[18] = r"""A run that fails is scored against the claim, as $A=0$ when the canary was included and as $A=1$
when it was not. Either choice can only lower $\delta_{\mathrm{LB}}$, so failed runs never make a
library look leakier than it is. Because the event $A$ is fixed before any run, no threshold or
number of guesses is chosen after the scores are seen; that step is what invalidates many reported
audit bounds~\cite{dorseuil2026selection}."""

NEW[19] = r"""Why does a smaller budget not help? Most of the generators we audit fit a model under their
privacy budget and then draw the release from it row by row. For generators of this shape, the size
of the leak can be stated without any reference to $\varepsilon$."""

NEW[20] = r"""The budget enters only through $\theta$, and its noise changes how often a listed value is drawn,
not whether the value is on the list. More noise blurs the counts instead of removing values, so
nothing drives $\pi$ to zero as the budget shrinks. In synthcity's PrivBayes, for example, the share
of released rows that carry a one-person value stays close to that of a uniform draw over the list
at every budget we tested (Section~\ref{sec:prevalence}), and a release of many rows then contains a
one-person value with probability close to one. The condition fails for a generator that can give a
listed value probability zero, for instance by clipping negative noisy counts. Such a generator can
release a one-person value less often, and the bound of Proposition~\ref{prop:runs} measures how
often."""

NEW[21] = r"""A common safeguard drops any category held by fewer than $k$ records. This does not remove the
structural zero; it only moves it to the $k$-th holder of a value."""
