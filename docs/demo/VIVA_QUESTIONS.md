# Viva questions — where the answer is, and the trap

Forty-eight questions an examiner is likely to ask. For each: **only** where in the repository the answer
lives, and the trap to avoid. The answers are deliberately not written here; read the evidence.

**Words that are always a trap:** "first", "novel" (without the caveat in
[`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §3.2), "validated", "safe",
"proves the release is private", "tamper-proof", "no leakage". The epsilon sweep (W14c) and the
second adversary (W14d) are merged into [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md)
and the paper tables; section F covers them.

**The audit ceiling is never ours to claim.** It is a corollary of Steinke et al. (Thm 2.1), named
the "maximum auditable epsilon" by Annamalai, Ganev & De Cristofaro (arXiv:2405.10994); reporting
it beside the result is the limit-of-detection (LoD) convention of MIQE 2.0 (Bustin et al.,
*Clinical Chemistry* 2025). See [`docs/MEASUREMENT_CONVENTIONS.md`](../../docs/MEASUREMENT_CONVENTIONS.md).

## A. The channel audit and its novelty

1. **What exactly is new in the channel audit?**
   Evidence: [`research/25_prior_art_release_auditing.md`](../../research/25_prior_art_release_auditing.md) "What survives as ours"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) "Novelty: what we may and may not claim".
   Trap: saying "first" or "we invented auditing non-ε channels"; the leak phenomena are partly known.

2. **Was the audit designed before the results were seen?**
   Evidence: [`docs/prereg/W14_channel_audit.md`](../../docs/prereg/W14_channel_audit.md), [`docs/prereg/W14b_channel_audit_extension.md`](../../docs/prereg/W14b_channel_audit_extension.md), [`docs/prereg/W14c_channel_audit_eps.md`](../../docs/prereg/W14c_channel_audit_eps.md), [`docs/prereg/W14d_second_adversary.md`](../../docs/prereg/W14d_second_adversary.md); each result's `preregistration_sha256` in `results/channel_audit/`.
   Trap: claiming preregistration for anything not listed there.

3. **Which channels leaked above the proved epsilon, and in how many configurations?**
   Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) generated tables (W14, and "Extension … (W14b)" with its prediction table).
   Trap: quoting a figure from memory; read it off the generated table.

4. **Does rounding a published score to three decimals fix the holdout leak?**
   Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14b bullet "W14's rounding … does not generalise" and column "C8 at 3 d.p.".
   Trap: repeating W14's single-case observation as a general mitigation.

5. **Why does the synthetic table (C1) read zero? Is it private?**
   Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "Predictions" P1 and "Limits"; [`results/DETECTION_FLOOR.md`](../../results/DETECTION_FLOOR.md) §3.
   Trap: "zero means safe"; it means not detected by this adversary.

6. **Your deterministic channels all read the same value. Is that their privacy loss?**
   Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "Limits" (ceiling of the run count).
   Trap: presenting the ceiling as the channel's true epsilon; it is a floor set by the instrument.

7. **Correlation error (C6) was never detected. So it does not leak?**
   Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) P2 and "Limits"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W10.
   Trap: "safe" or "absent"; say "not detected by this adversary at this sample size".

8. **Why one outlier and one typical target? Who chose them, and how?**
   Evidence: [`docs/prereg/W14b_channel_audit_extension.md`](../../docs/prereg/W14b_channel_audit_extension.md) "Design" (target rules); `scripts/run_channel_audit_ext.py::instance`.
   Trap: implying the targets were picked after looking at results.

9. **Is this a paper about synthetic data, or about release artefacts in general?**
   Evidence: [`docs/PROBLEM.md`](../../docs/PROBLEM.md) §1–§3; [`results/REAL_RELEASE_STUDY.md`](../../results/REAL_RELEASE_STUDY.md) "Reading" and "Limits".
   Trap: overgeneralising from synthetic-table releases to all DP releases.

10. **What would falsify your main claim?**
   Evidence: the predictions and reporting rules in [`docs/prereg/W14b_channel_audit_extension.md`](../../docs/prereg/W14b_channel_audit_extension.md); the generated prediction table in [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md).
   Trap: having no falsifiable statement; point at E5 (no missed leak).

## B. Differential privacy basics

11. **State the definition of (ε, δ)-DP your proof uses, and the neighbour relation.**
    Evidence: [`docs/threat_model.md`](../../docs/threat_model.md) §1–§2.
    Trap: mixing add/remove and replace-one neighbours.

12. **Why does the row count leak when the table is private?**
    Evidence: [`docs/design/PUBLIC_RELEASE_BOUNDARY.md`](../../docs/design/PUBLIC_RELEASE_BOUNDARY.md) "D2"; `synthproof/game/alice.py` module docstring.
    Trap: saying DP is "broken"; the count was never inside the mechanism.

13. **Why is knowing both candidate worlds fair to the attacker?**
    Evidence: `synthproof/game/alice.py` module docstring (threat model); [`docs/threat_model.md`](../../docs/threat_model.md) §1.
    Trap: conceding it is a cheat; it is the standard DP adversary.

14. **What does a published seed give away, and why?**
    Evidence: [`docs/design/PUBLIC_RELEASE_BOUNDARY.md`](../../docs/design/PUBLIC_RELEASE_BOUNDARY.md) "D5"; `research/release_boundary/seed_replay_probe.json`.
    Trap: "seeds are harmless metadata".

15. **Why are data-derived bounds a leak but declared bounds not?**
    Evidence: [`docs/design/PUBLIC_RELEASE_BOUNDARY.md`](../../docs/design/PUBLIC_RELEASE_BOUNDARY.md) inventory; [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14b bullet on outlier vs typical targets.
    Trap: claiming bounds always leak; they did not for a typical record.

16. **Why is a score on a real holdout outside epsilon?**
    Evidence: [`docs/design/PUBLIC_RELEASE_BOUNDARY.md`](../../docs/design/PUBLIC_RELEASE_BOUNDARY.md) "D4"; [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) P3/P4.
    Trap: "post-processing covers it"; it covers a training record, not a holdout record.

17. **How is the proved epsilon computed, and can a reader recompute it?**
    Evidence: [`docs/design/DP_RELEASE_LABEL_SPEC.md`](../../docs/design/DP_RELEASE_LABEL_SPEC.md) §5 (RB5); `synthproof/audit/boundary/epsilon.py`.
    Trap: "trust our accountant"; the checker recomposes it from the signed event list.

18. **What does the GDP lower bound estimate, and at what confidence?**
    Evidence: [`results/GDP_AUDIT.md`](../../results/GDP_AUDIT.md) "Setup" and "Honest limits"; [`docs/prereg/W9_gdp_audit.md`](../../docs/prereg/W9_gdp_audit.md).
    Trap: calling an audited lower bound "the epsilon of the release".

## C. The checker

19. **What does the checker read, and what can it not see?**
    Evidence: `synthproof/audit/boundary/__init__.py` module docstring ("What it can and cannot say"); [`docs/design/DP_RELEASE_LABEL_SPEC.md`](../../docs/design/DP_RELEASE_LABEL_SPEC.md) "The asymmetry principle".
    Trap: "it proves a release is private".

20. **Your checker over-flags. Isn't that a weakness?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "The checker against the measurements" and the W14b over-flag groups.
    Trap: hiding the over-flags; each group has a stated cause.

21. **Did the checker miss any leak?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14 table footer and W14b prediction E5.
    Trap: "validated"; the preregistered bar (every cell agrees) was not met.

22. **What is the difference between leak, unverifiable and note?**
    Evidence: `synthproof/audit/boundary/__init__.py` docstring; [`docs/design/DP_RELEASE_LABEL_SPEC.md`](../../docs/design/DP_RELEASE_LABEL_SPEC.md) §5.
    Trap: treating "unverifiable" as a pass.

23. **What does the Ed25519 signature prove?**
    Evidence: the Verify step of the Build page (see [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md)); [`docs/threat_model.md`](../../docs/threat_model.md) §2b T10.
    Trap: "the numbers are true"; it proves nobody changed them after signing.

24. **Who holds the key, and how would a reader know it is yours?**
    Evidence: [`docs/threat_model.md`](../../docs/threat_model.md) §2b T5–T7; the Verify step's key-fingerprint note.
    Trap: "the embedded key authenticates the publisher"; it only proves integrity.

25. **Could a producer simply lie in the sheet?**
    Evidence: [`docs/design/DP_RELEASE_LABEL_SPEC.md`](../../docs/design/DP_RELEASE_LABEL_SPEC.md) "The asymmetry principle"; RB2's "declared" case in `synthproof/audit/boundary/single_table.py`.
    Trap: claiming the checker detects lies; it can only show channels open.

26. **How did you test the checker itself?**
    Evidence: `tests/test_boundary_audit.py` (negative controls); [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) C12 (mutation score).
    Trap: citing coverage alone as correctness.

## D. Threats to validity

27. **Your auditor's ceiling — doesn't it make every zero meaningless?**
    Evidence: [`results/DETECTION_FLOOR.md`](../../results/DETECTION_FLOOR.md) §3; [`results/AUDITOR_COMPARISON.md`](../../results/AUDITOR_COMPARISON.md) "The limit is information-theoretic".
    Trap: defending the zero; say it is uninterpretable without the ceiling, which is why both ship.

28. **Is the ceiling your contribution?**
    Evidence: [`docs/MEASUREMENT_CONVENTIONS.md`](../../docs/MEASUREMENT_CONVENTIONS.md) §1–§2; `synthproof/audit/steinke.py` docstring.
    Trap: claiming the maths; it is a corollary of Steinke et al., and the reporting convention is borrowed from analytical chemistry.

29. **One adversary. Why should we believe "not detected"?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "A second adversary (W14d)" and "Limits"; [`results/LIRA_H2_W10.md`](../../results/LIRA_H2_W10.md).
    Trap: dismissing the question, or overselling W14d: it covers five configurations at epsilon 1 only (questions 44–47).

30. **Only epsilon 1?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "Other target epsilons (W14c)" and "Limits".
    Trap: overselling W14c: it repeats Adult and Bank with `pairwise` only (questions 41–43).

31. **Each dataset was cut to four columns. Does the result transfer to real tables?**
    Evidence: [`docs/prereg/W14b_channel_audit_extension.md`](../../docs/prereg/W14b_channel_audit_extension.md) "Design"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) caveats.
    Trap: claiming full-schema generality.

32. **You found and fixed bugs in your own pipeline. Why trust any number now?**
    Evidence: [`CORRECTIONS.md`](../../CORRECTIONS.md); the provenance gate `scripts/check_number_provenance.py`.
    Trap: minimising the corrections; they are the evidence that the process catches errors.

33. **A number in your slides disagrees with a file. Which is right?**
    Evidence: `scripts/build_results_docs.py --check` and `scripts/check_number_provenance.py`; the generated blocks in `results/*.md`.
    Trap: defending a hand-typed number; the generated file wins.

34. **Did canaries contaminate your measurements?**
    Evidence: [`results/CANARY_DOSE_RESPONSE.md`](../../results/CANARY_DOSE_RESPONSE.md) headline.
    Trap: quoting the retracted figure.

35. **Why should we trust the live demo's numbers?**
    Evidence: [`DEMO_SCRIPT.md`](DEMO_SCRIPT.md) header (how the screenshots were taken); `web/e2e/doors.spec.ts`.
    Trap: "the demo is representative"; it is one live release, the evidence is the committed audits.

## E. Prior art

36. **How is this different from a privacy label for DP (Dibia et al.)?**
    Evidence: [`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §2.1; [`docs/design/DP_RELEASE_LABEL_SPEC.md`](../../docs/design/DP_RELEASE_LABEL_SPEC.md) §4.2.
    Trap: claiming the label concept; ours adds the signature and the operating range.

37. **Practitioners already trust DP libraries. Why check releases?**
    Evidence: [`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §2.2.
    Trap: asserting the need without the citation.

38. **Haven't Ganev, Annamalai and colleagues already audited DP synthesizers, tightly?**
    Evidence: [`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §3.1; [`results/GDP_AUDIT.md`](../../results/GDP_AUDIT.md) "Honest limits".
    Trap: competing with their tight audits; the contribution is the artefact channels and the checker.

39. **Release gating exists (Five Safes, SACRO). What is different?**
    Evidence: [`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §3.2 (S3).
    Trap: calling data-blind refusal "novel"; state it as unrefuted.

40. **Machine-checkable dataset cards exist (Croissant). What does yours add?**
    Evidence: [`research/08_novelty_verdict.md`](../../research/08_novelty_verdict.md) §4.1; `synthproof/frontier/croissant.py`.
    Trap: calling Croissant integration future work, or claiming Croissant attests execution.

## F. The epsilon sweep (W14c) and the second adversary (W14d)

41. **Do the epsilon-1 leaks survive at other target epsilons?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "Other target epsilons (W14c)", both generated tables; [`research/paper_codaspy27/tables/channel_audit_eps.tex`](../../research/paper_codaspy27/tables/channel_audit_eps.tex); [`docs/prereg/W14c_channel_audit_eps.md`](../../docs/prereg/W14c_channel_audit_eps.md).
    Trap: generalising beyond the design (Adult and Bank, `pairwise`, two targets), or quoting a figure that is not read off the generated table.

42. **F3 held: the gap between the deterministic channels and the proved epsilon shrinks as epsilon grows. So privacy improves with epsilon?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14c bullet "F3 held for a structural reason, not an informative one"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W16.
    Trap: "F3 proves privacy improves with epsilon". Those channels sit at the instrument's ceiling at every epsilon, so the gap to a growing proved epsilon shrinks by construction; F3 says nothing about their true loss.

43. **Did the synthetic table (C1) ever get detected?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14c bullet "The synthetic table is detected once" and the C1 column; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W17.
    Trap: hiding the detection, or calling it a violation (it stays below the proved epsilon, so F1 holds).

44. **Two different adversaries agree. Is the channel audit validated now?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) "A second adversary (W14d)", G2 row and bullet "Neither adversary is uniformly stronger"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W23.
    Trap: "two adversaries agree so it is validated". The agreement is on deterministic channels and rules out one weakness of the gradient-boosted adversary, not every adversary; the preregistered "validated" bar for the checker is still not met.

45. **Neither adversary ever detected C6. Is it safe to publish the correlation error?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14d G5 row and bullet "C6 … is not detected by either adversary"; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W22.
    Trap: "C6 is safe". Say "not detected by either adversary"; C6 is computed from the training data, a stronger adversary could detect it, and the checker flags it for that reason.

46. **G4 failed. Isn't that just floating-point noise?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14d predictions table, G4 row, and bullet "G4 did not hold" (marked `INFERENCE:`, unverified, `CONFIDENCE: low`); [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W21.
    Trap: "G4 is just noise". The explanation is an unverified inference at low confidence; the prediction said "equal" and one value is materially different, so it is reported as a failed prediction.

47. **Which adversary is stronger?**
    Evidence: [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md) W14d table, C8 row; [`research/paper_codaspy27/tables/channel_audit_adversary.tex`](../../research/paper_codaspy27/tables/channel_audit_adversary.tex).
    Trap: ranking them. Neither is uniformly stronger on C8, and two values at the ceiling cannot be ranked against each other.

48. **Were W14c and W14d planned before their runs, and how would I check?**
    Evidence: [`docs/prereg/W14c_channel_audit_eps.md`](../../docs/prereg/W14c_channel_audit_eps.md), [`docs/prereg/W14d_second_adversary.md`](../../docs/prereg/W14d_second_adversary.md) (each committed alone before its run: `git log -- docs/prereg/`); `preregistration_sha256` in every file under `results/channel_audit/eps/` and `results/channel_audit/adversary/`; [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W24.
    Trap: presenting the post-hoc explanations (F3's structural reading, G4's inference) as preregistered; only the predictions were.

## G. Releases made by others (W14e) and the W14 P2 correction

49. **What did you measure in the NIST CRC archive, and why could you measure it at all?**
    Evidence: [`results/CRC_CHANNEL_AUDIT.md`](../../results/CRC_CHANNEL_AUDIT.md) "Row count, extremes and seeds, per algorithm"; [`docs/prereg/W14e_crc_real_releases.md`](../../docs/prereg/W14e_crc_real_releases.md); [`research/paper_codaspy27/EVIDENCE.md`](../../research/paper_codaspy27/EVIDENCE.md) W25.
    Trap: forgetting why it is possible. The archive publishes the private source excerpts beside the releases, so a channel can be checked against its source; nobody real is exposed.

50. **Three of your five W14e predictions failed. Doesn't that sink the result?**
    Evidence: the generated predictions table in [`results/CRC_CHANNEL_AUDIT.md`](../../results/CRC_CHANNEL_AUDIT.md); EVIDENCE.md W26–W28.
    Trap: explaining the failures away. P1 (row count share lower than predicted) and P4 (weak positive control) are reported as failed; P3 failing *is* the finding: SmartNoise AIM and MST were predicted clean and were not.

51. **The income value-set result: was it planned?**
    Evidence: [`docs/prereg/W14e_crc_real_releases.amendments.md`](../../docs/prereg/W14e_crc_real_releases.amendments.md) A1; EVIDENCE.md W29.
    Trap: calling it a tested prediction. It was defined after the first run (amendment A1) and is exploratory; the reproduction on the library is what makes the mechanism solid, not the post-hoc measure.

52. **Why do SmartNoise releases contain the private incomes at epsilon 1?**
    Evidence: [`results/CRC_CHANNEL_AUDIT.md`](../../results/CRC_CHANNEL_AUDIT.md) "The cause, traced in the library source" and "Reproduced on the library's default path".
    Trap: blaming DP or the noise. A numeric column with the text code `N` is typed categorical; `LabelTransformer` reads its category list from the private data with no noise and no budget (`needs_epsilon` is false), so every sampled value comes from the private set. A public range closes it (0 singletons released).

53. **Why does epsilon 1 release more one-person incomes than epsilon 10?**
    Evidence: the reproduction table and its "More noise discloses more of the list" bullet.
    Trap: "more noise is less private". The noise spreads samples over the whole category list, and every entry of that list is a private value; one seed per arm at the time, so it is a mechanism, not a rate.

54. **Is this a new vulnerability? Did you find it first?**
    Evidence: [`research/29_w14e_prior_work.md`](../../research/29_w14e_prior_work.md).
    Trap: "first". The class is known (Annamalai et al. call it metadata; Cebere et al. report data-derived domains in dpmm and diffprivlib); NIST measured record-level privacy over this archive (Howarth & Task, FCSM 2024). Say "we found no prior measurement of these channels in its DP releases, nor a report of this SmartNoise default".

55. **And synthcity?**
    Evidence: [`results/CRC_CHANNEL_AUDIT.md`](../../results/CRC_CHANNEL_AUDIT.md) synthcity bullet; EVIDENCE.md W32.
    Trap: saying "reproduced". The cause was read in the source (a `LabelEncoder` fitted on text columns before training, inverted on output), not run; one PATEGAN release does not copy and is unexplained.

56. **Did you tell the library authors?**
    Evidence: the team's sent reports (OpenDP security address, NIST CRC contact) and their dates.
    Trap: overclaiming. Say only what was actually sent and when, and that the results were already in the public repository; never imply OpenDP confirmed or fixed anything unless they did.

57. **Your results document said W14 P2 held. Now it says it failed. Which is it?**
    Evidence: [`CORRECTIONS.md`](../../CORRECTIONS.md) 2026-11-05; the generated W14 predictions table in [`results/CHANNEL_AUDIT.md`](../../results/CHANNEL_AUDIT.md).
    Trap: minimising it. P2 asked for all five naive channels above epsilon; C6 was not detected, so as preregistered it did not hold. No number changed; the verdict word was wrong, found when the predictions were made machine-scored.
