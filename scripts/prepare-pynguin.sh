#!/usr/bin/env bash
set -euo pipefail
PROJECT_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
PYNGUIN_ENV="${1:-adaptive-pynguin}"
LOCK_DIR="$PROJECT_ROOT/env-locks/pynguin"
mkdir -p "$LOCK_DIR"
if ! conda run -n "$PYNGUIN_ENV" python -c 'import sys' >/dev/null 2>&1; then
    if [[ -f "$LOCK_DIR/conda-linux-64.explicit" ]]; then
        conda create -n "$PYNGUIN_ENV" --file "$LOCK_DIR/conda-linux-64.explicit" -y
    else
        conda create -n "$PYNGUIN_ENV" python=3.10 pip -y
    fi
fi
# Verify the official release's declared Python compatibility before installation.
conda run -n "$PYNGUIN_ENV" python -c '
import json,sys,urllib.request
from pathlib import Path
from packaging.specifiers import SpecifierSet
metadata=json.load(urllib.request.urlopen("https://pypi.org/pypi/pynguin/0.47.0/json"))
requirement=metadata["info"]["requires_python"]
assert ".".join(map(str,sys.version_info[:3])) in SpecifierSet(requirement), requirement
assert sys.version_info[:2] == (3,10), sys.version
record={"version":metadata["info"]["version"],"requires_python":requirement,
        "source":"https://pypi.org/pypi/pynguin/0.47.0/json",
        "distributions":[{"filename":x["filename"],"sha256":x["digests"]["sha256"]} for x in metadata["urls"]]}
expected=Path(sys.argv[1])/"release-metadata.json"
if expected.exists():
    assert json.loads(expected.read_text()) == record, "Release metadata changed"
else:
    expected.write_text(json.dumps(record,indent=2)+"\n")
' "$LOCK_DIR"
if [[ -f "$LOCK_DIR/pip-requirements.txt" ]]; then
    conda run -n "$PYNGUIN_ENV" python -m pip install -r "$LOCK_DIR/pip-requirements.txt"
else
    conda run -n "$PYNGUIN_ENV" python -m pip install pynguin==0.47.0 slipcover==1.1.0
fi
conda run -n "$PYNGUIN_ENV" python -m pip check
if [[ ! -f "$LOCK_DIR/conda-linux-64.explicit" ]]; then
    conda list -n "$PYNGUIN_ENV" --explicit > "$LOCK_DIR/conda-linux-64.explicit"
fi
if [[ ! -f "$LOCK_DIR/pip-requirements.txt" ]]; then
    conda run -n "$PYNGUIN_ENV" python -c '
from importlib.metadata import distributions
from pathlib import Path
import sys
pins=sorted({"{}=={}".format(d.metadata["Name"],d.version) for d in distributions()},key=str.lower)
Path(sys.argv[1]).write_text("\n".join(pins)+"\n")
' "$LOCK_DIR/pip-requirements.txt"
fi
conda run -n "$PYNGUIN_ENV" python -c 'import importlib.metadata as m,sys; assert m.version("pynguin")=="0.47.0"; print(sys.version); print("Pynguin",m.version("pynguin"),"SlipCover",m.version("slipcover"))'
if [[ "${2:-}" == "--smoke" ]]; then
    PYNGUIN_INTERPRETER="$(conda run -n "$PYNGUIN_ENV" python -c 'import sys;print(sys.executable)')"
    conda run -n adaptive-testgen python -c '
import json,sys,tempfile,time
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1])/"src"))
from adaptive_testgen.execution.external import PynguinRunner
records=[]
fixtures={"constant":"def value() -> int:\n    return 42\n",
          "unexpected_exception":"def value() -> int:\n    return 1 // 0\n"}
for label,source in fixtures.items():
    with tempfile.TemporaryDirectory(prefix="pynguin-smoke-") as temporary:
        root=Path(temporary)
        (root/"subject.py").write_text(source)
        result=PynguinRunner(root,sys.argv[2],validation_python=sys.executable).run(
            "subject",["subject.py"],search_seconds=1,wall_seconds=30,seed=42)
        record=result.to_dict()
        record.update(fixture=label,fixture_source=source)
        records.append(record)
        print(label,result.diagnosis["category"],result.diagnosis.get("validation_outcome"))
output=Path(sys.argv[3])/time.strftime("smoke-%Y%m%dT%H%M%SZ.json",time.gmtime())
with output.open("x") as stream:
    json.dump({"api_calls":0,"scope":"handwritten_fixture_integration_not_benchmark_results","runs":records},stream,indent=2)
    stream.write("\n")
print("Evidence:",output)
assert records[0]["validation"]["outcome"] == "passed"
assert records[1]["validation"]["outcome"] == "skipped"
' "$PROJECT_ROOT" "$PYNGUIN_INTERPRETER" "$LOCK_DIR"
fi
