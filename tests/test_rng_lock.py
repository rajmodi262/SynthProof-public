"""D-RNG: every reseed of NumPy's GLOBAL generator holds one lock (synthproof/data/rng.py).

Releases now run on job worker threads. A global `np.random.seed` landing in the middle of
another thread's seeded sampling (private-PGM draws from the global generator inside
`numpy_global_seed`) would change both results, so every such call must sit inside
`with global_rng_lock():` / `with _GLOBAL_RNG_LOCK:` or inside `numpy_global_seed` itself.
"""

import ast
import threading
from pathlib import Path

from synthproof.data.dataset import TabularDataset
from synthproof.generators._marginal import _GLOBAL_RNG_LOCK, global_rng_lock, numpy_global_seed

ROOT = Path(__file__).resolve().parents[1] / "synthproof"
LOCKS = {"global_rng_lock", "_GLOBAL_RNG_LOCK"}


def _is_global_seed(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and node.func.attr == "seed"
        and isinstance(node.func.value, ast.Attribute)
        and node.func.value.attr == "random"
        and isinstance(node.func.value.value, ast.Name)
        and node.func.value.value.id in ("np", "numpy")
    )


def _holds_lock(item: ast.withitem) -> bool:
    expr = item.context_expr
    if isinstance(expr, ast.Call):
        expr = expr.func
    return isinstance(expr, ast.Name) and expr.id in LOCKS


def unlocked_global_seeds(source: str, filename: str = "<src>"):
    """(line, enclosing function) of every np.random.seed( not under the lock."""
    tree = ast.parse(source, filename)
    found = []

    def visit(node, locked: bool, func: str):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func = node.name
            locked = locked or node.name == "numpy_global_seed"
        if isinstance(node, (ast.With, ast.AsyncWith)) and any(_holds_lock(i) for i in node.items):
            locked = True
        if _is_global_seed(node) and not locked:
            found.append((node.lineno, func))
        for child in ast.iter_child_nodes(node):
            visit(child, locked, func)

    visit(tree, False, "<module>")
    return found


def test_every_global_numpy_seed_holds_the_rng_lock():
    offenders = []
    for path in sorted(ROOT.rglob("*.py")):
        for line, func in unlocked_global_seeds(path.read_text(encoding="utf-8"), str(path)):
            offenders.append(f"{path.relative_to(ROOT.parent)}:{line} in {func}")
    assert not offenders, "np.random.seed outside the global RNG lock: " + ", ".join(offenders)


def test_the_tripwire_catches_an_unlocked_seed():
    """Negative control: the scanner must see the pattern it forbids."""
    bad = "import numpy as np\ndef f():\n    np.random.seed(1)\n"
    good = "import numpy as np\ndef f():\n    with global_rng_lock():\n        np.random.seed(1)\n"
    assert unlocked_global_seeds(bad) == [(3, "f")]
    assert unlocked_global_seeds(good) == []


def test_the_lock_is_one_reentrant_lock():
    assert global_rng_lock() is _GLOBAL_RNG_LOCK
    with global_rng_lock():
        with numpy_global_seed(3):  # re-entrant: no deadlock
            pass


def test_building_the_toy_table_waits_for_a_thread_holding_numpy_global_seed():
    holding, release, built = threading.Event(), threading.Event(), threading.Event()

    def sampler():
        with numpy_global_seed(7):
            holding.set()
            release.wait(timeout=10)

    def builder():
        TabularDataset.create_synthetic_toy(num_rows=20, seed=1)
        built.set()

    t1 = threading.Thread(target=sampler)
    t1.start()
    assert holding.wait(timeout=10)
    t2 = threading.Thread(target=builder)
    t2.start()
    try:
        assert not built.wait(timeout=0.5), "the toy table reseeded inside another's sampling"
    finally:
        release.set()
    t1.join(timeout=10)
    t2.join(timeout=10)
    assert built.is_set()
