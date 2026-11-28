"""Iniciar junto com o computador."""
from __future__ import annotations

import sys
from pathlib import Path

from . import APP_ID, APP_NAME

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"


def _command() -> str:
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}" --background'
    main = Path(sys.argv[0]).resolve()
    exe = Path(sys.executable)
    pyw = exe.with_name("pythonw.exe")  # sem janela preta de console
    if sys.platform == "win32" and pyw.exists():
        exe = pyw
    return f'"{exe}" "{main}" --background'


def _desktop_file() -> Path:
    return Path.home() / ".config" / "autostart" / f"{APP_ID}.desktop"


def is_enabled() -> bool:
    if sys.platform == "win32":
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
                winreg.QueryValueEx(k, APP_ID)
            return True
        except OSError:
            return False
    return _desktop_file().exists()


def set_enabled(enabled: bool) -> None:
    if sys.platform == "win32":
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
            if enabled:
                winreg.SetValueEx(k, APP_ID, 0, winreg.REG_SZ, _command())
            else:
                try:
                    winreg.DeleteValue(k, APP_ID)
                except OSError:
                    pass
        return
    f = _desktop_file()
    if enabled:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(
            "[Desktop Entry]\nType=Application\n"
            f"Name={APP_NAME}\nExec={_command()}\nX-GNOME-Autostart-enabled=true\n"
        )
    else:
        f.unlink(missing_ok=True)
