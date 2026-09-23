from adaptive_testgen.schema import Coverage, Target


def test_branch_denominator_and_roundtrip():
    line = Target("p.py", 2)
    yes, no = Target("p.py", 2, 3), Target("p.py", 2, 4)
    coverage = Coverage({line, yes, no}, {line, yes})
    restored = Coverage.from_dict(coverage.to_dict())
    assert restored.missing == {no}
    assert restored.rates() == {"line": 1.0, "branch": 0.5}
    assert Coverage({line}, {line}).rates()["branch"] is None
