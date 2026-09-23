# Formal v5-r2 environment adaptation

These are exact Linux Conda/pip snapshots of two verified clones. Only Jedi and
Parso changed from their parents: jedi==0.19.2, parso==0.8.4. Original SUT source
and old environments are unchanged. See docs/formal-thonny-compatibility.md.

Reproduce from the preserved parent environments:

```bash
conda create -y -n adaptive-sut-thonny-formal-v5 --clone adaptive-sut-thonny-full-v1
conda create -y -n adaptive-coverup-formal-v5-r2 --clone adaptive-coverup-formal-v5
conda run -n adaptive-sut-thonny-formal-v5 python -m pip install --no-deps jedi==0.19.2 parso==0.8.4
conda run -n adaptive-coverup-formal-v5-r2 python -m pip install --no-deps jedi==0.19.2 parso==0.8.4
```

Run pip checks from a neutral directory with PYTHONPATH unset, then compare exact
installed distributions with the snapshots and repeat the original-source probes.
The native parent recipe is in env-locks/coverup-formal-v5; the Thonny SUT parent
locks are artifacts/benchmarks/full-environments-v2/thonny/. Conda explicit files
cover Conda packages only. Pip freeze includes original local wheel provenance;
rebuild the pinned upstream CoverUp wheel with scripts/prepare-coverup.sh rather
than treating an old machine-local file URL as portable. The clones and probes
are verified; a separate from-scratch reconstruction of these new locks has not
been performed. Native SlipCover1.0.16 stays separate from commonSUT1.1.0.
