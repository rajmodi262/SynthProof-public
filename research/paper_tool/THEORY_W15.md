# Theory note for W15 (technical, for checking; the paper's prose is the team's)

Notation. M is the generator, run once per input. Neighbours: add/remove (D vs D ∪ {x}) unless
stated. M is (ε, δ)-DP if P[M(D) ∈ S] ≤ e^ε P[M(D′) ∈ S] + δ for all neighbours and events S.
A failed fit is an output ⊥ (not in any event below).

## Proposition 1 (support witness; textbook, cited not claimed)
Let S be an event with P[M(D) ∈ S] = 0. If M is (ε, δ)-DP then δ ≥ P[M(D ∪ {x}) ∈ S], for
every ε ≥ 0. Same for replace-one neighbours D ∪ {y} vs D ∪ {x}, if P[M(D ∪ {y}) ∈ S] = 0.
*Proof.* Put S in the definition: P[M(D ∪ {x}) ∈ S] ≤ e^ε · 0 + δ. ∎
*Where it applies.* If M's category list for column c is the set of values of c in its input
and M only emits values from that list, then S = "token t appears in column c" has
probability 0 when no input row holds t. This is a property of the code, so the paper states it
with the source line cited (prereg: "conditional statement").

## Proposition 2 (the W15 estimator is valid without any code assumption)
Per run: Z = everything except the canary's inclusion (base rows, canary row, seed, shuffle),
B ~ Bernoulli(1/2) independent of Z, input D_Z ∪ {x_Z} if B = 1 else D_Z, A = 1[t ∈ output].
Let p1 = P[A = 1 | B = 1], p0 = P[A = 1 | B = 0]. If M is (ε, δ)-DP then p1 ≤ e^ε p0 + δ.
*Proof.* For each z the two inputs are neighbours, so P[A | B=1, Z=z] ≤ e^ε P[A | B=0, Z=z] + δ.
B ⟂ Z, so P[A | B=b] = E_Z P[A | B=b, Z]; take E_Z of both sides (linear). ∎
Runs use independent Z and B, so given the B's, x1 ~ Bin(n1, p1) and x0 ~ Bin(n0, p0)
independently. With one-sided Clopper–Pearson bounds L1 (level α/2) and U0 (level α/2),
P[L1 ≤ p1 and U0 ≥ p0] ≥ 1 − α (Bonferroni), hence with confidence ≥ 1 − α:
**δ ≥ δ_LB(ε) = max(0, L1 − e^ε U0) for every ε at once** (one event, all ε).
*Code:* `scripts/analyse_w15.py` `lower`, `upper`, `delta_lb`; closed forms tested in
`tests/test_analyse_w15.py::test_clopper_pearson_closed_forms`.
*Assumption to state:* runs are independent draws (pseudo-random seeds stand in for randomness).

## Proposition 3 (failed fits)
Scoring a failed run as A = 0 when B = 1 is exact (⊥ ∉ S). Scoring it as A = 1 when B = 0 can
only raise x0, so U0 can only grow and δ_LB can only shrink: conservative.
*Code:* `analyse_w15.counts`; tested in `test_failed_runs_are_conservative_on_both_sides`.

## Proposition 4 (why the earlier ε bound saturates; the "ceiling")
In one-run auditing with r guesses fixed in advance, all correct, the bound is the ε at which
P[Bin(r, q) ≥ r] = q^r = α with q = e^ε/(1+e^ε), i.e. **ε_max(r) = ln(α^{1/r} / (1 − α^{1/r}))**
(δ = 0), which grows like ln(r / ln(1/α)). So with every guess correct the bound reports r, not
the leak. *Verified* against `plantedbench.audit.ceiling(r)` to 1e-9
(`tests/test_analyse_w15.py::test_ceiling_has_the_closed_form_in_the_theory_note`):
r = 300 gives 4.60 and r = 2,000 gives 6.50, the paper's two headline numbers, so both are
exactly ceilings.

## Why W15 beats the ceiling
Proposition 2's bound depends on p1 and p0, not on how many guesses were made: more runs make
L1 approach p1 instead of pushing a number towards a cap. When p0 = 0 by construction
(Prop 1), the certified δ is about p1 at every ε, against configured δ of 1e-9 to 1e-6.

## Status of each proposition as a claim (18 Nov, after reading abstracts)
- Prop. 1: textbook consequence of the DP definition. **Cite, do not claim.**
- Prop. 2: the estimator and its validity argument are routine (averaging + Clopper-Pearson);
  present as method, not contribution.
- Prop. 3: method detail.
- Prop. 4: a one-line corollary of Steinke et al.'s one-run bound (the project recorded this as
  "killed as maths" in Aug 2026). Limits of one-run auditing are studied in depth by Keinan et al.
  (arXiv 2503.07199) and Xiang et al. (arXiv 2501.17750). **Cite them; do not claim it.**
- The contribution is the MEASUREMENT: certified δ for the data-derived-metadata channel of real
  DP synthesizers, from output alone (Gate 1).

## Proposition 5 (predicting the leak from the design) — candidate contribution, to be tested
Setting: the generator's category list for column c is read from the input, and it releases n
rows sampled i.i.d. from a fitted model that gives the canary's token t probability q (random:
it depends on the noise). Then the witness event has
    P[t appears | t included] = 1 − E[(1 − q)^n],     P[t appears | t excluded] = 0,
so the certified δ (Prop. 2) converges to p1 = 1 − E[(1 − q)^n] as runs grow.
For marginal-based generators (MST/AIM), q is driven by the noisy one-way count of t: true count
1 (the canary), plus Gaussian noise of scale σ set by the budget, projected to be non-negative and
normalised by the noisy total N. A first-order prediction is
    q ≈ max(0, 1 + σZ) / N,  Z ~ N(0, 1),   so   p1 ≈ 1 − E[(1 − max(0, 1 + σZ)/N)^n].
Test: compute σ from each library's own budget split at stated ε = 1 (read from its code, cite the
line), predict p1 per table, compare with W15's measured x1/n1 (95% intervals). If prediction and
measurement agree across libraries and tables, the paper has "theory that predicts the leak";
if not, the gap is reported and explained.
Status: derivation only; σ per library still to be read from source; no W15 number used.

## Proposition 6 (release-only certification) — candidate main contribution
Premise P (from source code): the generator's category list for column c is the set of values of
c in its input, and it emits values of c only from that list.
Claim. Let U ⊆ D be the records whose value of c is unique in D (|U| = S), A_j = 1[v_j in release],
M = Σ_j A_j. If the generator is (ε, δ)-DP under add/remove, then E[M] ≤ S·δ, hence for one
release P[M ≥ m] ≤ Sδ/m, i.e. δ ≥ α m / S with confidence 1 − α.
Proof. For j ∈ U, D − j does not contain v_j, so by P, P[A_j = 1 | D − j] = 0; the DP inequality on
the event {A_j = 1} gives P[A_j = 1 | D] ≤ δ. Linearity of expectation (no independence needed)
gives E[M] ≤ Sδ; Markov finishes. ∎
Pooling. For releases r = 1..R from independent runs of the same configuration on inputs D_r
(possibly different datasets), shares f_r = M_r/S_r ∈ [0, 1] satisfy E[f_r] ≤ δ because δ bounds
every neighbouring pair; Hoeffding gives δ ≥ mean(f) − sqrt(ln(1/α)/(2R)). ∎
Limits. One release cannot certify beyond α (all-or-nothing appearances are the worst case,
and tests/test_release_bound.py simulates it); pooling needs independent runs; P must be shown
per library from its code. Code: plantedbench/release_bound.py.
