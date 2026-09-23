"""Trusted native-command resource limits before entering Bubblewrap."""
from __future__ import annotations

import os
import resource
import sys


def main() -> None:
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    resource.setrlimit(resource.RLIMIT_AS, (2 * 1024**3, 2 * 1024**3))
    resource.setrlimit(resource.RLIMIT_FSIZE, (16 * 1024**2, 16 * 1024**2))
    resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
    resource.setrlimit(resource.RLIMIT_CPU, (120, 120))
    os.execv(sys.argv[1], sys.argv[1:])


if __name__ == '__main__':
    main()
