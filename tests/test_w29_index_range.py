"""W29 prediction D3 (docs/prereg/W29_ds_index_range.md), checked before any scored run:
with the canary excluded and every value's domain declared, DataSynthesizer's correlated-mode cell
space leaves out a declared value that sorts last, and keeps one that sorts first.
Runs in the DataSynthesizer env:  ../envs/dsvenv/Scripts/python.exe -m pytest tests/test_w29_index_range.py
"""
import sys
from pathlib import Path

import pytest

pytest.importorskip("DataSynthesizer")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))


def _space_and_index(prefix: str):
    import json
    import tempfile

    from DataSynthesizer.DataDescriber import DataDescriber

    import run_w15 as w15
    import run_w20 as w20

    table, run = "planted", 0
    base = w15.base_table(table)
    c = w15.canary(run, base, table)
    while c["included"]:  # D3 is about an excluded canary
        run += 1
        c = w15.canary(run, base, table)
    cat, _ = w15.TABLES[table]
    token = prefix + c["token"]
    c["token"] = token
    public = w15.public_domain(base, c, table)
    df = w20._typed(w15.input_table(base, c, seed=run), public)
    cats = {k: s[1] for k, s in public.items() if s[0] == "cat"}
    nums = {k: [s[1], s[2]] for k, s in public.items() if s[0] == "num"}
    with tempfile.TemporaryDirectory() as tmp:
        src, dom = Path(tmp) / "in.csv", Path(tmp) / "dom.json"
        df.to_csv(src, index=False)
        dom.write_text(json.dumps(cats))
        d = DataDescriber()
        d.describe_dataset_in_correlated_attribute_mode(
            str(src), epsilon=1.0, seed=0, attribute_to_is_categorical={k: True for k in cats},
            categorical_attribute_domain_file=str(dom), numerical_attribute_ranges=nums)
    bins = list(d.attr_to_column[cat].distribution_bins)
    assert token in bins  # the declared list really carries the absent token
    space = int(d.df_encoded[cat].max()) + 1  # PrivBayes.get_noisy_distribution_of_attributes
    return bins.index(token), space


def test_sorted_last_token_has_no_cell():
    idx, space = _space_and_index("")
    assert idx >= space


def test_sorted_first_token_has_a_cell():
    idx, space = _space_and_index("!")
    assert idx == 0 and idx < space
