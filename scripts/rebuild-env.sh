#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
name="${1:-adaptive-testgen-rebuild}"
conda create -y -n "$name" --file env-locks/linux-64.conda.txt
conda run -n "$name" python -m pip install -r env-locks/linux-64.pip.txt
conda run -n "$name" python -m pip install --no-deps --no-build-isolation -e .
# Public tokenizer vocabulary is a setup download, never a model/API request.
conda run -n "$name" python -c "import tiktoken; tiktoken.get_encoding('o200k_base')"
conda run --no-capture-output -n "$name" bash scripts/check.sh
