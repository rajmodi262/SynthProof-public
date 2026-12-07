"""W17 static check on fake package files: reading, classification and scoring."""
import importlib.util
import io
import tarfile
import zipfile
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "run_w17_static", Path(__file__).resolve().parents[1] / "scripts" / "run_w17_static.py")
w17 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w17)

MOD = "dpmm/processing/table_binner.py"
RX = r"categories\s*=\s*series\.unique\(\)"


def wheel(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, s in files.items():
            z.writestr(n, s)
    return b.getvalue()


def sdist(files: dict) -> bytes:
    b = io.BytesIO()
    with tarfile.open(fileobj=b, mode="w:gz") as t:
        for n, s in files.items():
            data = s.encode()
            ti = tarfile.TarInfo("pkg-1.0/" + n); ti.size = len(data)
            t.addfile(ti, io.BytesIO(data))
    return b.getvalue()


def test_present_absent_and_no_module():
    leak = w17.py_files(wheel({MOD: "x = 1\n    categories = series.unique().tolist()\n"}), "a.whl")
    fixed = w17.py_files(wheel({MOD: "categories = domain[col]\n"}), "a.whl")
    other = w17.py_files(wheel({"dpmm/other.py": "categories = series.unique()"}), "a.whl")
    assert w17.classify(leak, MOD, None, RX)["status"] == "present"
    assert w17.classify(fixed, MOD, None, RX)["status"] == "absent"
    assert w17.classify(other, MOD, None, RX)["status"] == "no module"


def test_sdist_top_folder_and_prefix_match():
    f = w17.py_files(sdist({"snsynth/transform/label.py": "self.categories[self.category] = val"}), "a.tar.gz")
    r = w17.classify(f, None, "snsynth/", r"self\.categories\[self\.category\]\s*=\s*val")
    assert r["status"] == "present" and r["lines"] == ["self.categories[self.category] = val"]


def test_public_option_is_reported():
    f = w17.py_files(wheel({MOD: "def fit(self, df, domain=None):\n categories = series.unique()"}), "a.whl")
    assert w17.classify(f, MOD, None, RX)["public_option"]


def test_v1_scoring():
    p, a, n = (dict(status=s) for s in ("present", "absent", "no module"))
    assert w17.score_v1([n, p, p]) == "held"
    assert w17.score_v1([p, a, p]) == "did not hold"
    assert w17.score_v1([n, n]) == "not testable"


def test_version_order():
    vs = ["0.3.6.1", "1.0.0", "0.3.10", "0.2.1", "0.3.6"]
    assert sorted(vs, key=w17.vkey) == ["0.2.1", "0.3.6", "0.3.6.1", "0.3.10", "1.0.0"]
