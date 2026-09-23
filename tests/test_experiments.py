from adaptive_testgen.generation.engine import RunConfig
from adaptive_testgen.generation.experiments import expand_matrix


def test_independent_factorial_matrix(tmp_path):
    (tmp_path / "m.py").write_text("def f(): return 1\n")
    base = RunConfig(str(tmp_path), "m.py", "f")
    variants = [
        {"strategy": strategy, "history": history}
        for strategy in ("full", "cfg")
        for history in ("retain", "reset")
    ]
    rows = expand_matrix(base, variants, repeats=3, budgets_usd=[0.1, 0.2])
    assert len(rows) == 24
    assert all(row["initial_tests"] is None for row in rows)
    assert {row["repeat"] for row in rows} == {0, 1, 2}
