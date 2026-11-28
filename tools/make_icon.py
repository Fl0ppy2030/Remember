"""Gera assets/icon.ico (usado pelo .exe e pelo instalador)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtGui import QGuiApplication, QImage

from app import theme

app = QGuiApplication([])
out = Path(__file__).resolve().parent.parent / "assets"
out.mkdir(exist_ok=True)
icon = theme.make_icon(None)
pm = icon.pixmap(256, 256)
pm.save(str(out / "icon.png"))
ok = QImage(pm.toImage()).save(str(out / "icon.ico"), "ICO")
if not ok:
    try:  # plano B, se esse Qt não escreve .ico
        from PIL import Image

        Image.open(out / "icon.png").save(out / "icon.ico", sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)])
        ok = True
    except Exception as e:
        print("Não consegui gerar o .ico:", e)
print("icon.ico gerado" if ok else "falhou")
