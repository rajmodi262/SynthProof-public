NEW = {}

NEW[49] = r"""\textbf{Mostly not. \WtwentysevenBlind{} of \WtwentysevenTests{} preregistered tests cannot tell a
leaking release from one that is private by proof.} Practitioners usually judge a synthetic release
with metrics computed from the release itself, and distance-based metrics are already known to miss
leaks that membership inference picks up~\cite{ganev2023inadequacy,yao2025dcr}. We checked whether such
metrics catch this leak in particular. For each table of Section~\ref{sec:natural}, we produced
\WtwentysevenReleasesPerArm{} releases with smartnoise-synth \texttt{mst} on its default path, which
certifies a leak there, and \WtwentysevenReleasesPerArm{} with the same mechanism given public
category lists, which certifies zero. In every run the input held one real person whose value nobody
else holds, and that value showed up in \WtwentysevenShareMin--\WtwentysevenShareMax\,\% of the leaking
releases, depending on the table. Each release was scored with three SDMetrics privacy metrics
(distance to closest record against the input and against a holdout, and new-row synthesis) and with
anonymeter's singling-out and inference risks, and the two groups were compared using a one-sided
Mann--Whitney test at $\alpha=\WtwentysevenAlpha$ (Bonferroni-adjusted for \WtwentysevenTests{} tests)."""

NEW[50] = r"""Our prediction that no test would distinguish the groups \WtwentysevenMOne{}:
\WtwentysevenSeparated{} of \WtwentysevenTests{} did, both on the Texas table, where SDMetrics' DCR
overfitting protection and new-row synthesis gave the leaking releases slightly lower scores
(Table~\ref{tab:w27}, Appendix~\ref{app:tables}). We did not test whether these two react to the
leaked value or to some other difference that the public lists introduce. The distance-to-closest-record
score went in the wrong direction on \WtwentysevenDcrBackwards{} of the three tables, rating the leaking
releases as more private. A release can contain a one-person value in most of its runs and still pass
the checks a practitioner is most likely to run.
}{}"""

NEW[57] = r"""\textbf{No. A suppression threshold moves the leak to the $k$-th holder of a value, as
Proposition~\ref{prop:boundary} predicts.} We tested two pipelines in a preregistered study on the real
tables of Section~\ref{sec:natural}. The first is mostlyai-engine's default call without DP, whose
rare-value protection keeps a category only when its count reaches a threshold drawn at random from
$\{5,6,7\}$. The second is a reference pipeline that recodes every category held by fewer than ten
rows to a public token and then runs smartnoise-synth \texttt{mst} at $\varepsilon=1$ on its
declared-list path, a pipeline that would be presented as $\varepsilon=1$ DP synthesis. In each run we
drew a real value held by exactly $k$ rows and either kept all of its holders or removed one of them.
At the boundary ($k=5$ and $k=10$) the value appeared only when all of its holders were present:
mostlyai-engine certifies $\delta_{\mathrm{LB}}(1)=\WtwentyeightMostlyMin{}$ to
$\WtwentyeightMostlyMax{}$ (\WtwentyeightTOneHeld{} of \WtwentyeightTOneTested{} tables), the
suppress-then-DP pipeline certifies $\WtwentyeightRefMax{}$ (\WtwentyeightTTwoHeld{} of
\WtwentyeightTTwoTested{}), and the value of a removed holder appeared \WtwentyeightExclSeen{} times
(\WtwentyeightTFourHeld{} of \WtwentyeightTFourTested{} cells). All controls certify zero
(\WtwentyeightTThreeHeld{} of \WtwentyeightTThreeTested{}): a value held by a single row is never kept,
and one held by eight rows is kept whether or not its holder is present (Table~\ref{tab:w28},
Appendix~\ref{app:tables}). All four predictions held. One control cell stopped at
\WtwentyeightRunsMin{} runs under the preregistered four-hour limit, which is above the 150-run
threshold. Raising the threshold is therefore a choice about who is exposed, not about whether anyone
is, and a deterministic suppression step placed in front of a DP mechanism invalidates its guarantee
for the holders of boundary values.
}{}"""

# Added sentences inside otherwise unchanged paragraphs: (original, humanised and corrected).
REPL = [
    (r"""More generally, Debenedetti et al.~\cite{debenedetti2023sidechannels} show that
components built from training statistics, such as tokenizers and deduplication filters, open side
channels that a DP training guarantee does not cover, and Tong et al.~\cite{tong2025tokenizer} infer
membership from the rare tokens in a tokenizer's vocabulary. A category list read from the data is
the tabular case of the same problem. Some recent designs avoid it by treating every domain as
public~\cite{nnona2026cortec}, and risk-equalised synthesis~\cite{asiaee2026riskequalized} protects
outlying records inside the mechanism; neither concerns the list a library reads by default.""",
     r"""More broadly, Debenedetti et al.~\cite{debenedetti2023sidechannels} show that even
data-processing components built from training statistics, such as tokenizers and deduplication
filters, open side channels that a DP training guarantee does not cover, and Tong et
al.~\cite{tong2025tokenizer} infer membership by analysing the rare tokens in a tokenizer's
vocabulary. A category list read from the data is the tabular version of the same problem. Some
recent designs sidestep it by treating every domain as public~\cite{nnona2026cortec}, and
risk-equalised synthesis~\cite{asiaee2026riskequalized} protects outlying records inside the mechanism;
neither addresses the list a library reads by default."""),
    (r"""Distance-based privacy metrics, which are widely used to vet releases, miss leaks that membership
inference finds~\cite{ganev2023inadequacy,yao2025dcr}.""",
     r"""Privacy metrics based on distance, which are widely used to vet releases, fail to detect leaks
that membership inference identifies~\cite{ganev2023inadequacy,yao2025dcr}."""),
    (r"""D'Silva et al.~\cite{dsilva2026graphaudit} certify lower bounds on the
privacy parameters of a DP graph-release mechanism from statistics of its released graphs, the same
statistical route as ours applied to a different kind of release. Zhang et
al.~\cite{zhang2024cannotprove} argue that membership inference cannot by itself prove that a
target's data was used, because its false-positive rate cannot be bounded without sampling from the
null hypothesis; under a structural zero that rate is zero by construction.""",
     r"""D'Silva et al.~\cite{dsilva2026graphaudit} use statistics of the released graphs to
certify lower bounds on the privacy parameters of a DP graph-release mechanism, a statistical route
similar to ours applied to a different kind of release. Zhang et al.~\cite{zhang2024cannotprove}
argue that membership inference alone cannot prove that a target's data was used, because an upper
limit on its false-positive rate cannot be set without sampling from the null hypothesis; under a
structural zero, however, that rate is zero by construction."""),
    (r"""The same min-count rule has been proposed against membership inference on
tokenizers~\cite{tong2025tokenizer}, and by the same argument a fixed threshold there moves the
boundary rather than removing it.""",
     r"""An analogous minimum-count rule has been suggested as a defence against membership
inference on tokenizers~\cite{tong2025tokenizer}, and by the same argument a fixed threshold there
shifts the boundary rather than removing it."""),
    (r"""The cause is in its code. In correlated mode, DataSynthesizer keeps the declared list and codes each
value by its position in that list, sorted; but the table to which it adds noise covers only the codes
from zero up to the largest code present in the input. A declared value that sorts after every value
present has no cell and can never be generated, so it becomes a structural zero exactly as a list read
from the data would. Our canary tokens sorted last in both tables. A preregistered follow-up reran
both cells unchanged except that the token was renamed to sort first. Both predictions held in""",
     r"""The cause lies in its code. In correlated mode, DataSynthesizer keeps the declared list and assigns
each value a code according to its position in that sorted list; yet the table to which it adds noise
covers only the codes from zero up to the highest code present in the input. A declared value that
sorts after every value present has no cell and is never generated, so it becomes a structural zero,
just as a list read from the data would. Our canary tokens sorted last in both tables. Following a
preregistration, both cells were rerun unchanged except that the token was renamed so that it sorts
first. Both predictions held in"""),
    (r"""The leak is therefore a data-derived index range, which a declared domain does not override;
one cell stopped at""",
     r"""The leak is thus a data-derived range of codes, which a declared domain does not override;
one cell stopped at"""),
    (r"""\item The release-level privacy metrics practitioners use do
    not reliably see it:""",
     r"""\item The release-level privacy metrics that practitioners use
    do not reliably detect it:"""),
]
