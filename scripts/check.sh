#!/usr/bin/env bash
set -euo pipefail
python -c 'import sys; assert "envs" in sys.prefix or "conda" in sys.prefix, "Use an explicit Conda environment"'
python -m ruff check src tests
python -m mypy src
python -m pytest -q
