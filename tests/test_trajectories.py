from copy import deepcopy

import pytest

from adaptive_testgen.evaluation.trajectories import trajectory
from adaptive_testgen.schema import Coverage, Target


def test_prefixes_reject_coverage_from_rejected_candidate():
    target = Target("subject.py", 2)
    initial = Coverage({target}, set()).to_dict()
    final = Coverage({target}, {target}).to_dict()
    result = {
        "run_id": "run",
        "valid": True,
        "initial_coverage": initial,
        "candidates": [
            {
                "round": 0,
                "accepted": True,
                "elapsed": 1,
                "coverage_after": final,
                "budget_after": {"actual_usd": 0.001, "reserved_usd": 0},
            }
        ],
    }
    points = trajectory(result)
    assert [p["line_rate"] for p in points] == [0, 1]
    assert points[-1]["branch_rate"] is None
    invalid = deepcopy(result)
    invalid["candidates"][0]["accepted"] = False
    with pytest.raises(ValueError, match="Rejected candidate"):
        trajectory(invalid)
