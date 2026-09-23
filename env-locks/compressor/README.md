# Optional CPU compressor environment

Conda base and core generator environments are not modified. Human-maintained
`environment.yml` pins primary dependencies; exact linux-64 reconstruction uses:

```bash
conda create -n adaptive-compressor-rebuild --file env-locks/compressor/conda-linux-64.explicit
conda run -n adaptive-compressor-rebuild python -m pip install \
  --extra-index-url https://download.pytorch.org/whl/cpu \
  -r env-locks/compressor/pip-linux-64.txt
conda run -n adaptive-compressor-rebuild python -m pip check
```

Prepare cache once with network access (approximately 713 MB Microsoft model plus
NLTK/tiktoken resources; CPU torch wheel approximately 179 MB):

```bash
conda run -n adaptive-compressor python scripts/prepare-compressor.py
```

Actual inference is offline, including tokenizer lookup:

```bash
conda run -n adaptive-testgen python scripts/prepare-compressor.py --verify \
  --python /root/miniconda3/envs/adaptive-compressor/bin/python \
  --proof artifacts/compressor/proof-v1.json
```

The full checkpoint commit is `5f0c82792b7ea14c6484e015b6a072009496b7f2`.
Weights and manifests remain in ignored `artifacts/compressor/`. No remote code
trust and no generation API calls. Different systems should replace interpreter
paths; subprocess runtime and model algorithm configuration remain separate.
