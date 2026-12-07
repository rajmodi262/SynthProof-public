# Theory for the novelty push (22 Nov 2026): the threshold boundary and why δ is the right quantity

Claude, for the authors to check. Notation as in main.tex, Section 3. Each statement below is
proved here and is meant to become a proposition, with its proof in Appendix A.

---

## T1. A suppression rule moves the structural zero; it does not remove it

**Setting.** Generator M builds column c's category list as {v : count_D(v) ≥ K}. Here K is a
random threshold drawn independently of D, with smallest possible value k_min and
q = Pr[K = k_min] > 0. A deterministic threshold k is the case K ≡ k, q = 1. M then fits a model
and releases n rows drawn independently from it. Every model gives each listed value probability
at least π > 0.

**Proposition (boundary zero).** Let v be held by exactly k_min rows of D ∪ {x}, one of them x.
Then:

- Pr[v ∈ M(D)] = 0;
- Pr[v ∈ M(D ∪ {x})] ≥ q·(1 − (1 − π)^n).

Any (ε, δ) claimed for M therefore needs δ ≥ q·(1 − (1 − π)^n), for every ε.

**Proof.**

1. On D, count(v) = k_min − 1 < K always, so v is never listed and never emitted.
2. On D ∪ {x}, v is listed whenever K = k_min, which happens with probability q. Given that it is
   listed, each of the n rows misses v with probability at most 1 − π, independently.
3. Proposition 1 (support witness) with S = {v appears} completes the proof. ∎

**Consequences:**

1. Raising k does not help. It only changes which people are exposed: the k-th holders of a value
   instead of the only holders.
2. Randomising k over a bounded range does not help either. It scales the bound by
   q = Pr[K = k_min]:
   - mostlyai-engine 2.4.0 without DP: K uniform on {5, 6, 7}, so q = 1/3;
   - "suppress below 10, then DP": q = 1.
3. **What does remove the zero** is a threshold on a *noisy* count whose noise has unbounded
   support, so that a count of k − 1 passes with positive probability. Laplace noise is one
   example. With Laplace(1/ε) noise, the pass probabilities at counts k and k − 1 differ by at
   most a factor e^ε, so the step is ε-DP for every value with count of at least 1 on both sides.
   The only remaining δ is the case of a count of 1 against 0 (an unobserved value is never
   considered). That is the τ rule:

   > τ ≥ 1 + ln(1/(2δ))/ε

**W28 tests this:**

- `mostly_vp` at k = 5 (predicted: certifies);
- the "suppress below 10, then smartnoise MST at ε = 1" pipeline at k = 10 (predicted:
  certifies);
- controls at k = 1 (suppressed on both sides) and k = 8 (kept on both sides) (predicted: zero).

---

## T2. Why the certificate is δ, not ε: refutation cost at the stated budget

The setting is a structural-zero leak: the event has p0 = 0 and p1 = p > 0. The true ε of such a
pipeline is unbounded.

**Proposition (cost of refuting a claim).** Run the audit with n0 excluded and n1 included runs,
and suppose x0 = 0 (as a structural zero forces). The one-sided Clopper–Pearson upper bound is
then exactly U0 = 1 − (α/2)^{1/n0} ≤ ln(2/α)/n0.

- **(a) Refuting δ.** δ_LB(ε_s) = L1 − e^{ε_s}·U0 exceeds a claimed δ_s whenever
  L1 > δ_s + e^{ε_s}·ln(2/α)/n0. Since L1 → p as n1 grows, a stated (ε_s, δ_s) with δ_s < p is
  refuted once both conditions hold:
  - n0 > e^{ε_s}·ln(2/α)/(p − δ_s), up to the deviation of L1 from p;
  - n1 is large enough for L1 to be close to p, which takes O(ln(1/α)/p²) runs in the worst case,
    and O(ln(1/α)/p) when p is close to 1 (Clopper–Pearson).

  For the stated ε_s = 1 and p of about 0.9 (W25 smartnoise MST), a few dozen runs suffice. This
  matches W15 and W25, where 200 runs certify about 0.73–0.79.
- **(b) What the same runs say about ε.** The largest ε at which δ_LB stays positive is
  ln(L1/U0) ≤ ln(n0/ln(2/α)). It grows only logarithmically in the number of runs, however large
  the true ε is (here, unbounded).

**Proof.**

1. For x0 = 0, the Clopper–Pearson upper bound solves (1 − U)^{n0} = α/2, so
   U0 = 1 − (α/2)^{1/n0}.
2. Since 1 − e^{−y} ≤ y, it follows that U0 ≤ ln(2/α)/n0.
3. (a) is the rearrangement of δ_LB(ε_s) > δ_s.
4. (b): δ_LB(ε) > 0 iff e^ε < L1/U0, and L1 ≤ 1. ∎

**Reading.**

- An ε audit of a structural-zero leak measures its own run count, not the leak. Both W24 (2,000
  runs, positive to ε = 5.57) and the one-run audits (capped at the ceiling) show this.
- A δ certificate at the *stated* ε needs a number of runs that grows only as e^{ε_s}/p. A claim
  is refuted at the budget it was made at, which is the decision a data holder faces.
- This is the formal reason the paper leads with δ.

**Check against data:** W24's largest positive ε should equal ln(L1/U0) from its counts.
`analyse_w24.largest_eps` computes exactly this. Part (b) is the general bound behind it.

---

## What is and is not claimed

- **T1** is new as stated, as far as one search pass found (22 Nov). k-anonymity-style
  suppression is known to be "not DP"; the boundary structural zero and its certified bound, with
  the randomised-threshold factor q, are what we add.
- **T2** is elementary. It formalises why a δ certificate beats an ε audit on support leaks. It
  rests on Clopper–Pearson and one-run auditing (Steinke et al.), both cited.
- Neither changes the mechanism analysis of any library. Both are statements about what an
  auditor can certify.
