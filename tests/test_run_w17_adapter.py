"""W17 A1 adapter: an old dpmm pipeline (synth/proc epsilon) gets the stated total epsilon."""
import importlib.util
import sys
import types
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))


class Old:
    def __init__(self, synth_epsilon=1, proc_epsilon=0.1, n_jobs=-1):
        self.total, self.n_jobs = synth_epsilon + proc_epsilon, n_jobs


def test_old_dpmm_api_gets_total_epsilon(monkeypatch):
    pkg, mod = types.ModuleType("dpmm"), types.ModuleType("dpmm.pipelines")
    mod.PIPELINE_DICT = {"mst": Old}
    monkeypatch.setitem(sys.modules, "dpmm", pkg)
    monkeypatch.setitem(sys.modules, "dpmm.pipelines", mod)
    spec = importlib.util.spec_from_file_location("run_w17", SCRIPTS / "run_w17.py")
    w17 = importlib.util.module_from_spec(spec); spec.loader.exec_module(w17)
    w17.install()
    p = mod.PIPELINE_DICT["mst"](epsilon=1.0, n_jobs=1)
    assert abs(p.total - 1.0) < 1e-12 and p.n_jobs == 1
