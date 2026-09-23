# Formal auxiliary CoverUp environment

`adaptive-coverup-formal-v5` is an independent Conda clone of the preserved native
CoverUp environment. Nine verified dependencies support the eight fixed auxiliary
modules, including py-backwards initialization and thonny's deferred Jedi/Parso
imports. Existing package versions were unchanged; `pip check` passes. This is
selected-module readiness, not a complete Thonny IDE or pytutils application setup.

All eight native sandbox import checks pass, including original source path/hash
assertions. Evidence: `artifacts/formal-coverup-env-preflight-v5/results-clone.json`.
Native SlipCover remains 1.0.16; canonical final replay uses the separate common
SUT interpreter with SlipCover 1.1.0. Never substitute native coverage denominators.

Reconstruct from repository root into a new environment:

```bash
conda create -n adaptive-coverup-formal-rebuild --file env-locks/coverup-formal-v5/conda-linux-64.explicit -y
conda run -n adaptive-coverup-formal-rebuild python -m pip install -r env-locks/coverup-formal-v5/pip-linux-64.txt
conda run -n adaptive-coverup-formal-rebuild python scripts/prepare-coverup.py --output artifacts/baselines/coverup-formal-rebuild --install
conda run -n adaptive-coverup-formal-rebuild python -m pip check
```

The adjacent upstream checkout must contain commit
`130238ebedff38c7671a4a7d47fbea942f13b527`. Installed upstream source hashes, not wheel
timestamps, are the source identity boundary. `pip-freeze.raw.txt` preserves the
original local wheel URL; the portable pip lock excludes it and installs CoverUp
through the separate source preparation step. No API is required for setup.

The clone was checked, but this additional reconstruction command has not yet been
executed. Runtime receipts and the draft matrix must use the actual verified
interpreter. Full native fake-broker integration is a separate validation gate.

Actual upstream fake-broker integration subsequently passed4 tests in7.10s
using this clone; receipt `artifacts/verification/formal-coverup-clone-integration.json`.
