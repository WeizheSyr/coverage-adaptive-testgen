"""Real phase reports and conservative source-preserving candidate selection."""
import copy
import sys

import pytest

from adaptive_testgen.execution import Runner
from adaptive_testgen.generation.salvage import salvage_candidate


@pytest.fixture
def runner(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "subject.py").write_text("def value():\n    return 7\n")
    return Runner(root, sys.executable, timeout=15)


def test_real_partial_subset_preserves_helpers_and_replays(runner):
    code = ("import pytest\nfrom subject import value\n"
            "@pytest.fixture\ndef helper():\n    return value()\n"
            "def test_good(helper):\n    assert helper == 7\n"
            "def test_bad(helper):\n    assert helper == 8\n")
    original = runner.run({"test_candidate.py": code}, ["subject.py"])
    assert original.outcome == "assertion"
    assert not original.coverage.covered
    decision = salvage_candidate(code, original, "test_candidate.py")
    assert decision["eligible"], decision
    assert decision["included"] == ["test_good"]
    assert decision["excluded"] == ["test_bad"]
    assert decision["code"] == code[:code.index("def test_bad")]
    replay = runner.stable_suite({"test_candidate.py": decision["code"]}, ["subject.py"])
    assert replay.outcome == "passed"
    assert replay.coverage.covered
    assert len(replay.details["replay"]) == 2


@pytest.mark.parametrize("bad", [
    "@pytest.mark.parametrize('x', [0, 1])\ndef test_bad(x):\n    assert x == 0\n",
    "@pytest.mark.skip\ndef test_bad():\n    assert False\n",
    "@pytest.mark.xfail\ndef test_bad():\n    assert False\n",
    "@pytest.mark.xfail\ndef test_bad():\n    assert True\n",
    "@pytest.mark.xfail(strict=True)\ndef test_bad():\n    assert True\n",
    "@pytest.fixture\ndef broken():\n    raise ValueError('setup')\ndef test_bad(broken):\n    pass\n",
    "@pytest.fixture\ndef broken():\n    yield 1\n    assert False\ndef test_bad(broken):\n    assert broken == 1\n",
])
def test_skips_xfails_and_any_bad_parameter_or_phase_remove_whole_function(runner, bad):
    prefix = "import pytest\nfrom subject import value\ndef test_good():\n    assert value() == 7\n"
    code = prefix + bad
    original = runner.run({"test_candidate.py": code}, ["subject.py"])
    decision = salvage_candidate(code, original, "test_candidate.py")
    assert decision["eligible"], (decision, original.to_dict())
    assert decision["included"] == ["test_good"]
    assert decision["excluded"] == ["test_bad"]
    assert "def test_bad" not in decision["code"]
    assert "@pytest.mark" not in decision["code"]
    assert runner.run({"test_candidate.py": decision["code"]}, ["subject.py"]).outcome == "passed"


def test_collection_and_classes_refused(runner):
    for code in ["import nonexistent_package\ndef test_good(): pass\n",
                 "class TestCase:\n    def test_bad(self): assert False\ndef test_good(): pass\n"]:
        original = runner.run({"test_candidate.py": code}, ["subject.py"])
        assert not salvage_candidate(code, original, "test_candidate.py")["eligible"]


def test_missing_duplicate_wrong_file_and_xfail_metadata_fail_closed(runner):
    code = "def test_good(): pass\ndef test_bad(): assert False\n"
    original = runner.run({"test_candidate.py": code}, ["subject.py"])
    assert salvage_candidate(code, original, "test_candidate.py")["eligible"]
    assert not salvage_candidate(code, original, "different.py")["eligible"]
    interrupted = copy.deepcopy(original)
    interrupted.returncode = 3
    assert not salvage_candidate(code, interrupted, "test_candidate.py")["eligible"]
    for mutation in ["missing", "duplicate", "unknown", "collection", "item", "xfail", "malformed_when", "malformed_outcome"]:
        changed = copy.deepcopy(original)
        report = changed.details["test_report"]
        if mutation == "missing":
            report["phases"].pop()
        elif mutation == "duplicate":
            report["phases"].append(report["phases"][0])
        elif mutation == "unknown":
            report["phases"][0]["nodeid"] = "test_candidate.py::unknown"
        elif mutation == "collection":
            report["collection_complete"] = False
        elif mutation == "item":
            report["items"][0]["definition_lineno"] = 1000
        elif mutation == "xfail":
            report["phases"][0]["xfail"] = "false"
        else:
            report["phases"][0][mutation.removeprefix("malformed_")] = []
        assert not salvage_candidate(code, changed, "test_candidate.py")["eligible"], mutation
