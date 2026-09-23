"""Trusted resource-limit launcher, used before entering Bubblewrap."""
from __future__ import annotations

import json
import os
import resource
import sys
from pathlib import Path


def main() -> None:
    config = json.loads(Path(sys.argv[1]).read_text())
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_FSIZE, (config["file_limit"], config["file_limit"]))
    resource.setrlimit(resource.RLIMIT_AS, (config["memory_limit"], config["memory_limit"]))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    os.execv(config["command"][0], config["command"])


if __name__ == "__main__":
    main()
