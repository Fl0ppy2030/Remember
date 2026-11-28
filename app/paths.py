"""Onde ficam os arquivos do app (banco de dados, token do Google, sons)."""
import os
import sys
from pathlib import Path

from . import APP_ID


def data_dir() -> Path:
    override = os.environ.get("AGENDA_FOFA_HOME")
    if override:
        d = Path(override)
    else:
        if sys.platform == "win32":
            base = Path(os.environ.get("APPDATA", str(Path.home())))
        elif sys.platform == "darwin":
            base = Path.home() / "Library" / "Application Support"
        else:
            base = Path(os.environ.get("XDG_DATA_HOME", str(Path.home() / ".local" / "share")))
        d = base / APP_ID
    d.mkdir(parents=True, exist_ok=True)
    return d


def app_dir() -> Path:
    """Pasta do .exe (quando compilado) ou do projeto."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).parent
    return Path(__file__).resolve().parent.parent
