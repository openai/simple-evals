"""Load this checkout as the simple-evals package when running pytest."""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path

_REPO = Path(__file__).resolve().parent

# types.py would otherwise shadow the standard library module named types.
sys.path[:] = [p for p in sys.path if Path(p).resolve() != _REPO]

# Register the checkout as the simple-evals package whatever its directory is called.
if "simple-evals" not in sys.modules:
    _spec = importlib.machinery.ModuleSpec("simple-evals", None, is_package=True)
    _spec.submodule_search_locations = [str(_REPO)]
    sys.modules["simple-evals"] = importlib.util.module_from_spec(_spec)
