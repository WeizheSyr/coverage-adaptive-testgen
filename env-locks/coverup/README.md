# CoverUp compatibility environment

Python 3.11; CoverUp 0.6.1 source pinned to
130238ebedff38c7671a4a7d47fbea942f13b527. This reconstructs the explicit transport
adaptation environment, not the historical Docker image.

```bash
conda create -n adaptive-coverup-rebuild --file env-locks/coverup/conda-linux-64.explicit -y
conda run -n adaptive-coverup-rebuild python -m pip install -r env-locks/coverup/pip-linux-64.txt
conda run -n adaptive-coverup-rebuild python scripts/prepare-coverup.py --install
conda run -n adaptive-coverup-rebuild python -m pip check
RUN_COVERUP_INTEGRATION=1 \
  COVERUP_TEST_RECEIPT=/root/SANER-2027/coverage-adaptive-testgen/artifacts/baselines/coverup-historical/source-receipt.json \
  COVERUP_TEST_PYTHON=/root/miniconda3/envs/adaptive-coverup-rebuild/bin/python \
  conda run -n adaptive-testgen python -m pytest tests/test_coverup_adapter.py tests/test_coverup_integration.py -q
```

`prepare-coverup.py` requires the adjacent upstream Git checkout containing the
historical commit. It preserves the immutable archive, builds a wheel from a
throwaway extraction and writes a source hash receipt. Wheel build timestamps may
change wheel hashes, so the installed source hashes are the verification boundary.
No model/API calls are made during setup. Conda provides pip itself; the pip lock
excludes local Conda build URLs and CoverUp, installed from the archive separately.

Verified original/rebuild environments: 61 package versions and 17 CoverUp Python
file hashes agree. See artifacts/baselines/coverup-historical/rebuild-proof.json.
Important compatibility pins: litellm 1.63.14, openai 1.68.2, pytest 8.3.3,
pytest-cleanslate 1.0.6, slipcover 1.0.16. Full transitive versions are in the lock.
