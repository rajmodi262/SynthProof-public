# W28 amendments

## A1 (22 Nov 2026, before the full run; only the 2 pilot fits exist, outcomes unread)
The pilot measured `mostly_vp` at 54.4 s and `ref_supp10` at 21.1 s per fit. Nine `mostly_vp`
cells of 200 runs would take about 22 hours. Changes:
1. `mostly_vp` runs its boundary cell (k = 5) on all three tables, and its controls (k = 1, k = 8)
   on `diabetes_diag` only: 5 mostlyai cells instead of 9. T1 and T4 are unchanged; T3's
   mostlyai controls are scored on diabetes only.
2. Two lanes: m = the 5 mostlyai cells on the GPU (`LOKY_MAX_CPU_COUNT=4`, orphans cleaned);
   r = the 6 `ref_supp10` cells, then W27 (releases, then metrics). Records:
   `results/w28/w28.jsonl` (lane r) and `results/w28/w28_m.jsonl` (lane m).
Nothing else changes.
3. Metric smoke (holdout scored as a stand-in release, no study release involved) found SDMetrics 0.33 needs multi-table metadata and a table name for the DCR metrics; run_w27.py fixed before any W27 release existed.
