"""W22: W15's runs read as a membership-inference attack (docs/prereg/W22_attack_view_of_w15.md).
Derived from results/planted_bench/w15_summary.json; no new fits."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from analyse_w15 import ALPHA, lower, upper  # noqa: E402  same Clopper-Pearson as W15

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "results/planted_bench/w15_summary.json"
OUT = ROOT / "results/w22/w22_attack.json"


def attack(ch: dict) -> dict:
    n1, x1, n0, x0 = ch["n1"], ch["x1"], ch["n0"], ch["x0"]
    tpr, fpr = x1 / n1, x0 / n0
    return dict(n1=n1, x1=x1, n0=n0, x0=x0, tpr=tpr, fpr=fpr,
                tpr_ci95=[lower(x1, n1, ALPHA / 2), upper(x1, n1, ALPHA / 2)],
                fpr_upper=upper(x0, n0, ALPHA / 2),  # = W15's U0
                adv_lb=max(0.0, lower(x1, n1, ALPHA / 2) - upper(x0, n0, ALPHA / 2)),
                bal_acc=(tpr + 1 - fpr) / 2)


def main() -> None:
    s = json.loads(SRC.read_text(encoding="utf-8"))
    out = {}
    for cell, c in s["cells"].items():
        out[cell] = dict(role=c["role"], tested=c["tested"],
                         **{ch: attack(c[ch]) for ch in ("cat", "num") if c.get(ch)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(dict(prereg="docs/prereg/W22_attack_view_of_w15.md",
                                   source=str(SRC.relative_to(ROOT)), cells=out), indent=1))
    for cell, r in out.items():
        if r["tested"] and "cat" in r:
            a = r["cat"]
            print(f"{cell:26s} {r['role']:8s} TPR {a['tpr']:.2f} [{a['tpr_ci95'][0]:.2f},"
                  f"{a['tpr_ci95'][1]:.2f}]  FPR {a['fpr']:.2f} (<= {a['fpr_upper']:.3f})"
                  f"  adv >= {a['adv_lb']:.2f}")


if __name__ == "__main__":
    main()
