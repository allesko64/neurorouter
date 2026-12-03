"""Phase 16.1 — installable package shell without FastAPI on core import."""

from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]


def _purge_modules(prefixes: tuple[str, ...]) -> None:
    doomed = [
        name
        for name in list(sys.modules)
        if name in prefixes or any(name.startswith(p + ".") for p in prefixes)
    ]
    for name in doomed:
        del sys.modules[name]


def test_t16_1_import_neuroroute_does_not_import_fastapi():
    _purge_modules(("neuroroute", "fastapi"))

    import neuroroute

    assert neuroroute.__version__
    assert "fastapi" not in sys.modules
    # Reloading should stay clean too.
    importlib.reload(neuroroute)
    assert "fastapi" not in sys.modules


def test_t16_1_package_metadata_points_at_src_layout():
    pyproject = (BACKEND_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert 'name = "neuroroute"' in pyproject
    assert 'where = ["src"]' in pyproject
    assert "[project.optional-dependencies]" in pyproject
    assert "fastapi" in pyproject
    # FastAPI must not be a core dependency block item before optional-dependencies.
    core, _, rest = pyproject.partition("[project.optional-dependencies]")
    assert "fastapi" not in core
    assert "fastapi" in rest


@pytest.mark.slow
def test_t16_1_editable_install_in_subprocess():
    """Optional heavier check: fresh interpreter can import after editable install."""
    subprocess.run(
        [sys.executable, "-m", "pip", "install", "-e", str(BACKEND_ROOT), "-q"],
        check=True,
        cwd=str(BACKEND_ROOT),
    )
    code = (
        "import sys\n"
        "mods=[m for m in list(sys.modules) if m=='fastapi' or m.startswith('fastapi.')]\n"
        "for m in mods: del sys.modules[m]\n"
        "import neuroroute\n"
        "assert neuroroute.__version__\n"
        "assert 'fastapi' not in sys.modules\n"
        "print('ok', neuroroute.__version__)\n"
    )
    out = subprocess.check_output([sys.executable, "-c", code], text=True)
    assert out.strip().startswith("ok ")
