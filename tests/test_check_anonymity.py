import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "check_anonymity", Path(__file__).resolve().parents[1] / "scripts" / "check_anonymity.py")
anon = importlib.util.module_from_spec(spec)
spec.loader.exec_module(anon)


def test_flags_author_names_but_not_words_that_contain_them(tmp_path):
    f = tmp_path / "paper.tex"
    f.write_text("a trajectory of points\nwritten by Raj Modi\n")
    hits = anon.scan([str(f)])
    assert any(":2: 'Raj'" in h for h in hits) and any(":2: 'Modi'" in h for h in hits)
    assert not any(":1:" in h for h in hits)


def test_clean_file_passes(tmp_path):
    f = tmp_path / "paper.tex"
    f.write_text("We audit synthetic data generators.\n")
    assert anon.scan([str(f)]) == []
