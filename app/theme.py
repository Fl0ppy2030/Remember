"""Visual fofo, estilo apps Linux (GNOME / elementary): cantos redondos, cores pastel, bem limpinho."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QIcon, QPainter, QPen, QPixmap

LIGHT = dict(
    BG="#FFF7FA", PANEL="#FFFFFF", BORDER="#F4DDE8", ACCENT="#FF8FB1", ACCENT_DARK="#F0709B",
    ACCENT_SOFT="#FFE3EE", TEXT="#5A4A62", MUTED="#A394AB", FAINT="#CDBFD3",
    OTHER_BG="#FFFBFD", PRESSED="#FFD1E0", PRIMARY_HOVER="#F0709B", DANGER="#C2476B", DANGER_BG="#FFE6EC",
)
DARK = dict(
    BG="#1E1A24", PANEL="#2A2431", BORDER="#40374A", ACCENT="#FF8FB1", ACCENT_DARK="#FF9DBB",
    ACCENT_SOFT="#40303F", TEXT="#EDE4F2", MUTED="#A99BB3", FAINT="#5A4E64",
    OTHER_BG="#241F2A", PRESSED="#55384F", PRIMARY_HOVER="#F27BA2", DANGER="#FF8FA8", DANGER_BG="#3E2531",
)

# nome -> (fundo, texto, rótulo)
CHIPS_LIGHT = {
    "rosa": ("#FFD1E0", "#8A3556", "Rosinha"),
    "lilas": ("#E4D6FA", "#5B3E96", "Lilás"),
    "menta": ("#CFF3E2", "#2F7455", "Menta"),
    "pessego": ("#FFE2CC", "#9A5A2A", "Pêssego"),
    "ceu": ("#D3E8FF", "#2F5E96", "Céu"),
    "amarelo": ("#FFF3B8", "#85691A", "Mel"),
}
CHIPS_DARK = {
    "rosa": ("#5A2E43", "#FFC2D8", "Rosinha"),
    "lilas": ("#43365F", "#D9C8FF", "Lilás"),
    "menta": ("#24493B", "#B5EBD2", "Menta"),
    "pessego": ("#5A3E2A", "#FFD4B0", "Pêssego"),
    "ceu": ("#2A4262", "#C0DDFF", "Céu"),
    "amarelo": ("#544821", "#FFEFA3", "Mel"),
}
DOT = {"rosa": "#FF8FB1", "lilas": "#A98BEA", "menta": "#6CCDA2", "pessego": "#FFA971", "ceu": "#6DB1F5", "amarelo": "#F2CB3D"}

MODE = "light"
PALETTE = CHIPS_LIGHT


def set_mode(mode: str) -> None:
    """Troca entre 'light' e 'dark'. Depois chame app.setStyleSheet(style_with_arrow(...))."""
    global MODE, PALETTE, BG, PANEL, BORDER, ACCENT, ACCENT_DARK, ACCENT_SOFT, TEXT, MUTED, FAINT
    global OTHER_BG, PRESSED, PRIMARY_HOVER, DANGER, DANGER_BG
    MODE = "dark" if mode == "dark" else "light"
    pal = DARK if MODE == "dark" else LIGHT
    PALETTE = CHIPS_DARK if MODE == "dark" else CHIPS_LIGHT
    globals().update(pal)


set_mode("light")

_ICON_PINK = "#FF8FB1"
_ICON_PINK_DARK = "#F0709B"

FONT_STACK = '"Nunito", "Segoe UI", "Noto Sans", "Ubuntu", "Cantarell", "DejaVu Sans", sans-serif'

def build_qss() -> str:
    return f"""
* {{ font-family: {FONT_STACK}; color: {TEXT}; font-size: 13px; }}
QMainWindow, QDialog {{ background: {BG}; }}
QToolTip {{ background: {PANEL}; color: {TEXT}; border: 1px solid {BORDER}; border-radius: 8px; padding: 4px 8px; }}

#topbar {{ background: {PANEL}; border-bottom: 1px solid {BORDER}; }}
#appTitle {{ font-size: 17px; font-weight: 800; color: {ACCENT_DARK}; }}
#monthTitle {{ font-size: 20px; font-weight: 800; }}
#syncLabel {{ color: {MUTED}; font-size: 12px; }}

QPushButton {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px;
    padding: 7px 14px; font-weight: 700;
}}
QPushButton:hover {{ background: {ACCENT_SOFT}; border-color: {ACCENT}; }}
QPushButton:pressed {{ background: {PRESSED}; }}
QPushButton#primary {{ background: {ACCENT}; border: 1px solid {PRIMARY_HOVER}; color: white; }}
QPushButton#primary:hover {{ background: {PRIMARY_HOVER}; }}
QPushButton#danger {{ color: {DANGER}; }}
QPushButton#danger:hover {{ background: {DANGER_BG}; border-color: {DANGER}; }}
QPushButton#nav {{ padding: 4px 0; min-width: 34px; max-width: 34px; font-size: 16px; border-radius: 17px; }}
QPushButton#ghost {{ background: transparent; border: none; color: {MUTED}; }}
QPushButton#ghost:hover {{ background: {ACCENT_SOFT}; color: {ACCENT_DARK}; }}

#weekHeader {{ color: {MUTED}; font-weight: 800; font-size: 12px; }}

#dayCell {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 14px; }}
#dayCell[other="true"] {{ background: {OTHER_BG}; }}
#dayCell[selected="true"] {{ background: {ACCENT_SOFT}; border: 2px solid {ACCENT}; }}
#dayCell:hover {{ border-color: {ACCENT}; }}
#dayNum {{ font-weight: 800; font-size: 12px; color: {TEXT}; background: transparent; }}
#dayNum[other="true"] {{ color: {FAINT}; }}
#dayNum[today="true"] {{ background: {ACCENT}; color: white; border-radius: 11px; }}
#moreLabel {{ color: {MUTED}; font-size: 11px; font-weight: 700; background: transparent; }}

#side {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 18px; }}
#sideTitle {{ font-size: 17px; font-weight: 800; }}
#sideSub {{ color: {MUTED}; font-size: 12px; }}
#sectionLabel {{ color: {MUTED}; font-weight: 800; font-size: 11px; letter-spacing: 1px; }}
#empty {{ color: {MUTED}; background: {BG}; border: 1px dashed {BORDER}; border-radius: 14px; padding: 14px; }}

#eventCard {{ background: {BG}; border: 1px solid {BORDER}; border-radius: 14px; }}
#eventCard:hover {{ border-color: {ACCENT}; background: {ACCENT_SOFT}; }}
#cardTitle {{ font-weight: 800; background: transparent; }}
#cardTime {{ color: {MUTED}; font-size: 12px; background: transparent; }}

QLineEdit, QPlainTextEdit, QDateEdit, QTimeEdit, QComboBox {{
    background: {PANEL}; border: 1px solid {BORDER}; border-radius: 10px; padding: 6px 10px;
    selection-background-color: {ACCENT}; selection-color: white;
}}
QLineEdit:focus, QPlainTextEdit:focus, QDateEdit:focus, QTimeEdit:focus, QComboBox:focus {{ border: 1px solid {ACCENT}; }}
QLineEdit[invalid="true"] {{ border: 1px solid {DANGER}; background: {DANGER_BG}; }}
QComboBox::drop-down, QDateEdit::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {PANEL}; border: 1px solid {BORDER}; selection-background-color: {ACCENT_SOFT}; selection-color: {TEXT}; outline: none; }}
QCalendarWidget QWidget {{ background: {PANEL}; }}
QCalendarWidget QAbstractItemView:enabled {{ selection-background-color: {ACCENT}; selection-color: white; }}
QCheckBox {{ spacing: 8px; font-weight: 700; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border-radius: 6px; border: 1px solid {BORDER}; background: {PANEL}; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT_DARK}; }}
#fieldLabel {{ color: {MUTED}; font-weight: 800; font-size: 11px; letter-spacing: 1px; }}

QMenu {{ background: {PANEL}; border: 1px solid {BORDER}; border-radius: 12px; padding: 6px; }}
QMenu::item {{ padding: 7px 22px 7px 14px; border-radius: 8px; }}
QMenu::item:selected {{ background: {ACCENT_SOFT}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 5px 8px; }}

QScrollArea {{ border: none; background: transparent; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {ACCENT}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QMessageBox {{ background: {BG}; }}

#toast {{ background: {PANEL}; border: 2px solid {ACCENT}; border-radius: 20px; }}
#toastTitle {{ font-weight: 800; color: {ACCENT_DARK}; font-size: 12px; letter-spacing: 1px; background: transparent; }}
#toastEvent {{ font-weight: 800; font-size: 16px; background: transparent; }}
#toastTime {{ color: {MUTED}; background: transparent; }}
"""


def chip_style(color: str) -> str:
    bg, fg, _ = PALETTE.get(color, PALETTE["rosa"])
    return (f"background: {bg}; color: {fg}; border-radius: 8px; padding: 2px 7px; "
            f"font-size: 11px; font-weight: 700;")


def make_icon(day: "int | None" = None) -> QIcon:
    """Ícone fofo de calendarinho (com o número do dia, se informado)."""
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        s = float(size)
        # corpo rosa
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(_ICON_PINK)))
        p.drawRoundedRect(QRectF(s * 0.06, s * 0.12, s * 0.88, s * 0.82), s * 0.22, s * 0.22)
        # folha branca
        p.setBrush(QBrush(QColor("white")))
        p.drawRoundedRect(QRectF(s * 0.14, s * 0.34, s * 0.72, s * 0.52), s * 0.14, s * 0.14)
        # argolinhas
        p.setBrush(QBrush(QColor("#FFD1E0")))
        pen = QPen(QColor(_ICON_PINK_DARK))
        pen.setWidthF(max(1.0, s * 0.03))
        p.setPen(pen)
        for cx in (0.32, 0.68):
            p.drawRoundedRect(QRectF(s * (cx - 0.06), s * 0.04, s * 0.12, s * 0.22), s * 0.06, s * 0.06)
        # número / coração
        p.setPen(QColor(_ICON_PINK_DARK))
        f = QFont()
        f.setBold(True)
        if day is not None and size >= 24:
            f.setPixelSize(int(s * 0.38))
            p.setFont(f)
            p.drawText(QRectF(s * 0.14, s * 0.34, s * 0.72, s * 0.52), Qt.AlignCenter, str(day))
        else:
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(_ICON_PINK)))
            c = QPointF(s * 0.5, s * 0.62)
            r = s * 0.11
            p.drawEllipse(QPointF(c.x() - r * 0.9, c.y() - r * 0.5), r, r)
            p.drawEllipse(QPointF(c.x() + r * 0.9, c.y() - r * 0.5), r, r)
            p.drawPolygon([QPointF(c.x() - r * 1.85, c.y() - r * 0.15), QPointF(c.x() + r * 1.85, c.y() - r * 0.15),
                           QPointF(c.x(), c.y() + r * 1.7)])
        p.end()
        icon.addPixmap(pm)
    return icon


def style_with_arrow(folder) -> str:
    """QSS completo + setinha das caixas de seleção (gerada como PNG, pra funcionar em qualquer sistema)."""
    from pathlib import Path

    path = Path(folder) / f"chevron_{MODE}.png"
    if not path.exists():
        pm = QPixmap(24, 24)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        pen = QPen(QColor(ACCENT_DARK))
        pen.setWidthF(2.6)
        pen.setCapStyle(Qt.RoundCap)
        pen.setJoinStyle(Qt.RoundJoin)
        p.setPen(pen)
        p.drawPolyline([QPointF(6, 9), QPointF(12, 15), QPointF(18, 9)])
        p.end()
        pm.save(str(path))
    url = path.as_posix()
    return build_qss() + (f"QComboBox::down-arrow, QDateEdit::down-arrow {{ image: url({url}); width: 14px; height: 14px; }}")
