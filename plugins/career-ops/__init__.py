"""career-ops — Hermes Agent plugin directory-loader bridge.

This top-level __init__.py replicates the Hermes namespace-package loader
pattern (hermes_cli/plugins.py: _load_dir_module) so relative imports inside
the career_ops sub-package work correctly under both:
  - Hermes gateway / CLI (hermes_plugins.career_ops namespace)
  - Direct script execution (python3 plugins/career-ops/cli.py)
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def _load_package() -> ModuleType:
    """Load the career_ops sub-package from the adjacent directory."""
    package_dir = Path(__file__).resolve().parent / "career_ops"
    init_file = package_dir / "__init__.py"

    # If sub-package directory doesn't exist, the modules are flat in this dir
    # (legacy layout). Load self as the package.
    if not init_file.exists():
        # Fall back to loading from current directory
        from career_ops import register as _reg  # type: ignore[import-not-found]
        return type(sys)("career_ops_fallback")

    spec = importlib.util.spec_from_file_location(
        "career_ops",
        init_file,
        submodule_search_locations=[str(package_dir)],
    )
    if spec is None or spec.loader is None:
        raise ImportError(f"Cannot load career_ops from {init_file}")

    module = importlib.util.module_from_spec(spec)
    sys.modules["career_ops"] = module
    spec.loader.exec_module(module)
    return module


try:
    _package = _load_package()
    register = _package.register
except ImportError:
    # Direct import fallback for flat layout
    from career_ops import register  # type: ignore[import-not-found,no-redef]

__all__ = ["register"]
