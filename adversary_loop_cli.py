"""Console-script entry point for the Adversary Framework.

Installed as the ``adversary-loop`` command via ``pyproject.toml``. The
``scripts/`` source directory is laid out for flat imports
(``from cache import ...``, ``from tasks.base_task import ...``). When pip
installs it, that directory becomes the ``adversary_loop`` package, so flat
imports no longer resolve by default. This shim locates that package directory
and puts it on ``sys.path`` first, keeping the flat-import style working both
when run from a source checkout and when installed.
"""
from __future__ import annotations

import sys

# When running from a source checkout, scripts/ sits next to this file and is
# already importable. When installed, the package lives under site-packages.
# Import the package, then add its directory to sys.path so its sibling modules
# (cache, tasks.*) are importable by their flat names.
import adversary_loop  # noqa: E402

_pkg_paths = list(getattr(adversary_loop, "__path__", []))
for _p in _pkg_paths:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from loop import cli  # noqa: E402


def main() -> None:
    cli()


if __name__ == "__main__":
    main()
