# Facts for the "Guidance for practitioners" section (team writes it; Claude collected these)

Every row comes from the installed library source (paths are relative to `site-packages`) or from
our own committed code. Read on 19 Nov 2026. Versions as in W15 and W18.

| Library (version) | Where the category list is read from the data | How to declare it instead | Our evidence that declaring works |
|---|---|---|---|
| smartnoise-synth 1.0.8 (mst, aim, mwem, pacsynth, the GANs) | `snsynth/transform/type_map.py:91-103` creates a `LabelTransformer` for inferred categorical columns; `label.py:20-27` fits it on the data | pass `transformer=TableTransformer([...])` whose label transformers carry a **public** list and do not fit on data (our `scripts/run_repair_and_sweep.py:53` `_public_label`), with `preprocessor_eps=0.0`; numeric columns need `BinTransformer(lower=, upper=)` with public bounds | W14j repair: "not detected" for mst and aim at stated ε = 1 (`results/planted_bench/repair_and_sweep.json`); W15 control `sn_mst_public` |
| dpmm 0.1.9 (mst, aim, priv-bayes) | `dpmm/processing/table_binner.py:139-147`: with no domain it logs "PrivacyLeakage: No categorical domain provided ... will be imputed" and uses `series.unique()` | `pipeline.fit(df, domain={"col": {"categories": [...]}})` (numeric: `{"lower": .., "upper": ..}`), `dpmm/pipelines/base.py:56-94` | the warning is the library's own; the W14u repair across libraries was planned but has not run, so **do not claim a measured repair for dpmm** |
| DataSynthesizer 0.1.13 | `datatypes/AbstractAttribute.py:49` `distribution_bins = self.data_dropna.unique()` when no domain is given | `describe_dataset_in_correlated_attribute_mode(..., categorical_attribute_domain_file=<json>, numerical_attribute_ranges={...})`, `DataDescriber.py:133-150`, used at `:95-98` | none measured: state it as the library's documented option |
| synthcity 0.2.12 (privbayes) | `plugins/privacy/plugin_privbayes.py:150-158` `LabelEncoder().fit(data[col])` | **no public-domain argument found** in the privbayes plugin; the practical advice is to fit on data whose categorical columns are already mapped to a public code list, or to avoid it for sensitive rare categories | static only (W18 verdict) |
| synthcity 0.2.12 (aim, pategan, dpgan) | `tabular_aim.py:87` domain from `X.nunique()`; `tabular_encoder.py:128` `encoder.fit(feature)` | as above | static only |
| dpart 0.1.2 (DP engines) | `dpart/dpart.py:84-87` `categories = sorted(series.unique())`, with a `PrivacyLeakWarning` when ε is set | (team: check the dpart README for its bounds/categories argument before claiming one) | static only |
| DPSynth 0.5.0 | the domain is **required**: `dpsynth.calibrate(config, domains, ...)` | `domain.OpenSetCategoricalAttribute()` (documented path) or `CategoricalAttribute(possible_values=[public list])` | W14o: the declared arm certifies at most 1.0; the same mechanism with a list read from data certifies far more (`\WoDeclared{}` vs `\WoDerived{}`); W15 controls |
| mostlyai-engine 2.4.0 (DP) | does **not** read a raw list: `_encoding_types/tabular/categorical.py:77` keeps categories with `dp_non_rare(..., threshold=5)`; value protection is on by default (`analysis.py:107`) | nothing to do on the default path | W18 static verdict "no"; the witness result arrives with W18 |

## What `plantedbench witness` checks in CI (for the guidance section)
- `plantedbench witness`: plant rare canaries, run the generator as a black box, and certify δ_LB.
  It needs no source access. CI gate: commit 5c51a6a; usage is in the plantedbench README.
- Release-only check (`plantedbench/release_bound.py`): from a published release and its source table,
  it certifies δ without running anything. It needs the structural premise: the output domain equals
  the input values.

## Cautions to keep in the text
- A library warning ("PrivacyLeakage", "PrivacyLeakWarning") does not stop the release. The default
  path still emits the values.
- Declaring a domain fixes this channel only. Other data-derived parameters (numeric bounds, row
  count) need their own public values.
- Do not say a library "is insecure". Say "its default path reads X from the data, and its
  documentation offers Y".
