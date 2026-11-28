"""Peças da interface: célula do dia, etiquetinha de evento, cartão e janela de edição."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from PySide6.QtCore import QDate, QSize, Qt, QTime, Signal
from PySide6.QtGui import QFontMetrics
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDateEdit, QDialog, QFrame, QHBoxLayout, QLabel, QLineEdit,
                               QMessageBox, QPlainTextEdit, QPushButton, QToolButton, QVBoxLayout, QWidget)

from . import theme
from .storage import COLORS, Event, local_now, new_id

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro",
         "novembro", "dezembro"]
DIAS = ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"]


def day_title(d: date) -> str:
    return f"{DIAS[d.weekday()].capitalize()}, {d.day} de {MESES[d.month - 1]}"


class TimeCombo(QComboBox):
    """Horário em fatias de 15 min, mas dá pra digitar qualquer hora (ex.: 9:07)."""

    def __init__(self, t: time):
        super().__init__()
        self.setEditable(True)
        self.setMaxVisibleItems(10)
        for h in range(24):
            for m in (0, 15, 30, 45):
                self.addItem(f"{h:02d}:{m:02d}")
        self._last = t
        self.setTime(t)
        self.lineEdit().editingFinished.connect(self._normalize)

    def setTime(self, t: time) -> None:
        self._last = t
        self.setCurrentText(f"{t.hour:02d}:{t.minute:02d}")

    def time(self) -> time:
        txt = self.currentText().strip().lower().replace("h", ":")
        try:
            if ":" in txt:
                h, m = txt.split(":", 1)
                return time(int(h), int(m or 0))
            if txt.isdigit():
                return time(int(txt), 0)
        except ValueError:
            pass
        return self._last

    def _normalize(self) -> None:
        self.setTime(self.time())


class Chip(QLabel):
    """Etiquetinha colorida de um evento dentro da célula do dia."""
    clicked = Signal(str)

    def __init__(self, ev: Event):
        super().__init__()
        self.ev = ev
        prefix = "" if ev.all_day else f"{ev.start_local:%H:%M} "
        self._full = prefix + ev.title
        self.setStyleSheet(theme.chip_style(ev.color))
        self.setToolTip(f"{ev.title}\n{ev.time_label()}")
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumWidth(10)
        self.setFixedHeight(20)
        self.setText(self._full)

    def resizeEvent(self, e):
        fm = QFontMetrics(self.font())
        self.setText(fm.elidedText(self._full, Qt.ElideRight, max(10, self.width() - 16)))
        super().resizeEvent(e)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.ev.id)
            e.accept()


class DayCell(QFrame):
    selected = Signal(object)       # date
    new_here = Signal(object)       # date (duplo clique)
    open_event = Signal(str)

    MAX_CHIPS = 2

    def __init__(self, day: date, events: list[Event], *, today: bool, other: bool, is_selected: bool):
        super().__init__()
        self.day = day
        self.setObjectName("dayCell")
        self.setProperty("other", other)
        self.setProperty("selected", is_selected)
        self.setMinimumSize(96, 92)
        self.setCursor(Qt.PointingHandCursor)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(8, 6, 8, 6)
        lay.setSpacing(3)

        num = QLabel(str(day.day))
        num.setObjectName("dayNum")
        num.setProperty("other", other)
        num.setProperty("today", today)
        num.setFixedSize(22, 22)
        num.setAlignment(Qt.AlignCenter)
        lay.addWidget(num, alignment=Qt.AlignLeft)

        for ev in events[: self.MAX_CHIPS]:
            chip = Chip(ev)
            chip.clicked.connect(self.open_event)
            lay.addWidget(chip)
        extra = len(events) - self.MAX_CHIPS
        if extra > 0:
            more = QLabel(f"+{extra} mais")
            more.setObjectName("moreLabel")
            lay.addWidget(more)
        lay.addStretch()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.selected.emit(self.day)

    def mouseDoubleClickEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.new_here.emit(self.day)


class EventCard(QFrame):
    clicked = Signal(str)

    def __init__(self, ev: Event, show_date: bool = False):
        super().__init__()
        self.ev = ev
        self.setObjectName("eventCard")
        self.setCursor(Qt.PointingHandCursor)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 10, 12, 10)
        row.setSpacing(10)

        bar = QFrame()
        bar.setFixedWidth(6)
        bar.setStyleSheet(f"background: {theme.DOT.get(ev.color, theme.ACCENT)}; border-radius: 3px; border: none;")
        row.addWidget(bar)

        col = QVBoxLayout()
        col.setSpacing(1)
        title = QLabel(ev.title)
        title.setObjectName("cardTitle")
        title.setWordWrap(True)
        when = ev.time_label()
        if show_date:
            d = ev.first_day
            when = f"{d.day:02d}/{d.month:02d} · {when}"
        time_l = QLabel(when)
        time_l.setObjectName("cardTime")
        col.addWidget(title)
        col.addWidget(time_l)
        if ev.notes.strip():
            note = QLabel(ev.notes.strip().splitlines()[0][:60])
            note.setObjectName("cardTime")
            col.addWidget(note)
        row.addLayout(col, 1)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.clicked.emit(self.ev.id)


REMINDERS = [("Sem lembrete", -1), ("Na hora", 0), ("5 minutos antes", 5), ("10 minutos antes", 10),
             ("15 minutos antes", 15), ("30 minutos antes", 30), ("1 hora antes", 60), ("1 dia antes", 1440)]


class EventDialog(QDialog):
    """Criar / editar compromisso."""

    def __init__(self, parent, ev: "Event | None" = None, day: "date | None" = None):
        super().__init__(parent)
        self.setWindowTitle("Novo compromisso" if ev is None else "Editar compromisso")
        self.setModal(True)
        self.setMinimumWidth(440)
        self.deleted = False
        self._editing = ev is not None
        self._id = ev.id if ev else new_id()
        self._gid = ev.gid if ev else None
        self._color = ev.color if ev else "rosa"
        self.result_event: "Event | None" = None

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(8)

        head = QLabel("Novo compromisso 🌸" if ev is None else "Editar compromisso ✏️")
        head.setObjectName("sideTitle")
        root.addWidget(head)

        self.title = QLineEdit(ev.title if ev else "")
        self.title.setPlaceholderText("O que vai acontecer?")
        root.addWidget(self._label("TÍTULO"))
        root.addWidget(self.title)

        self.all_day = QCheckBox("O dia todo")
        root.addWidget(self.all_day)

        # datas e horas
        base = day or local_now().date()
        if ev:
            s_dt = ev.start_local
            e_dt = ev.end_local
            if ev.all_day:
                s_date, e_date = ev.start, ev.end - timedelta(days=1)  # type: ignore[operator]
                s_time, e_time = time(9, 0), time(10, 0)
            else:
                s_date, e_date, s_time, e_time = s_dt.date(), (e_dt - timedelta(microseconds=1)).date() if e_dt > s_dt else s_dt.date(), s_dt.time().replace(tzinfo=None), e_dt.time().replace(tzinfo=None)
        else:
            now = local_now()
            if base == now.date():
                first = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
            else:
                first = datetime.combine(base, time(9, 0)).astimezone()
            s_date, s_time = first.date(), first.time().replace(tzinfo=None)
            last = first + timedelta(hours=1)
            e_date, e_time = last.date(), last.time().replace(tzinfo=None)

        self.s_date = self._date_edit(s_date)
        self.s_time = self._time_edit(s_time)
        self.e_date = self._date_edit(e_date)
        self.e_time = self._time_edit(e_time)
        root.addWidget(self._label("COMEÇA"))
        root.addLayout(self._pair(self.s_date, self.s_time))
        root.addWidget(self._label("TERMINA"))
        root.addLayout(self._pair(self.e_date, self.e_time))

        root.addWidget(self._label("LEMBRETE"))
        self.remind = QComboBox()
        for text, val in REMINDERS:
            self.remind.addItem(text, val)
        cur = ev.remind if ev else 10
        idx = self.remind.findData(cur)
        if idx < 0:
            self.remind.addItem(f"{cur} minutos antes", cur)
            idx = self.remind.count() - 1
        self.remind.setCurrentIndex(idx)
        root.addWidget(self.remind)

        root.addWidget(self._label("COR"))
        colors = QHBoxLayout()
        colors.setSpacing(8)
        self.swatches: dict[str, QToolButton] = {}
        for name in COLORS:
            b = QToolButton()
            b.setCheckable(True)
            b.setFixedSize(28, 28)
            b.setToolTip(theme.PALETTE[name][2])
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, n=name: self._pick_color(n))
            self.swatches[name] = b
            colors.addWidget(b)
        colors.addStretch()
        root.addLayout(colors)
        self._pick_color(self._color)

        root.addWidget(self._label("NOTAS"))
        self.notes = QPlainTextEdit(ev.notes if ev else "")
        self.notes.setPlaceholderText("Detalhes, local, link…")
        self.notes.setFixedHeight(70)
        root.addWidget(self.notes)

        btns = QHBoxLayout()
        btns.setContentsMargins(0, 8, 0, 0)
        if self._editing:
            d = QPushButton("Excluir")
            d.setObjectName("danger")
            d.clicked.connect(self._delete)
            btns.addWidget(d)
        btns.addStretch()
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Salvar")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self._save)
        btns.addWidget(cancel)
        btns.addWidget(save)
        root.addLayout(btns)

        self._dur = self._current_duration()
        self.all_day.toggled.connect(self._toggle_all_day)
        self.s_date.dateChanged.connect(self._start_changed)
        self.s_time.currentTextChanged.connect(self._start_time_changed)
        self.e_date.dateChanged.connect(self._end_changed)
        self.e_time.currentTextChanged.connect(self._end_changed)
        self.all_day.setChecked(bool(ev and ev.all_day))
        self._toggle_all_day(self.all_day.isChecked())
        self.title.setFocus()

    # ---- helpers de montagem ---------------------------------------------
    @staticmethod
    def _label(text: str) -> QLabel:
        l = QLabel(text)
        l.setObjectName("fieldLabel")
        return l

    @staticmethod
    def _date_edit(d: date) -> QDateEdit:
        w = QDateEdit(QDate(d.year, d.month, d.day))
        w.setCalendarPopup(True)
        w.setDisplayFormat("dd/MM/yyyy")
        return w

    @staticmethod
    def _time_edit(t: time) -> TimeCombo:
        return TimeCombo(t)

    @staticmethod
    def _pair(a: QWidget, b: QWidget) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(8)
        row.addWidget(a, 3)
        row.addWidget(b, 2)
        return row

    def _pick_color(self, name: str) -> None:
        self._color = name
        for n, b in self.swatches.items():
            dot = theme.DOT[n]
            ring = theme.TEXT if n == name else "transparent"
            b.setChecked(n == name)
            b.setStyleSheet(f"QToolButton {{ background: {dot}; border: 3px solid {ring}; border-radius: 14px; }}")

    def _toggle_all_day(self, on: bool) -> None:
        self.s_time.setVisible(not on)
        self.e_time.setVisible(not on)

    def _start_dt(self) -> datetime:
        return datetime.combine(self.s_date.date().toPython(), self.s_time.time())

    def _end_dt(self) -> datetime:
        return datetime.combine(self.e_date.date().toPython(), self.e_time.time())

    def _current_duration(self) -> timedelta:
        d = self._end_dt() - self._start_dt()
        return d if d > timedelta(0) else timedelta(hours=1)

    def _apply_duration(self) -> None:
        end = self._start_dt() + self._dur
        self.e_date.blockSignals(True)
        self.e_time.blockSignals(True)
        self.e_date.setDate(QDate(end.year, end.month, end.day))
        self.e_time.setTime(end.time())
        self.e_date.blockSignals(False)
        self.e_time.blockSignals(False)

    def _start_changed(self, qd: QDate) -> None:  # mudou o dia de início: o fim acompanha
        self._apply_duration()

    def _start_time_changed(self, _text: str) -> None:
        self._apply_duration()

    def _end_changed(self, *_a) -> None:
        d = self._end_dt() - self._start_dt()
        if d > timedelta(0):
            self._dur = d

    # ---- ações -------------------------------------------------------------
    def _delete(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Excluir compromisso")
        box.setText("Excluir este compromisso? Ele também some do celular.")
        yes = box.addButton("Excluir", QMessageBox.DestructiveRole)
        box.addButton("Cancelar", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            self.deleted = True
            self.accept()

    def _save(self) -> None:
        title = self.title.text().strip()
        if not title:
            self.title.setProperty("invalid", True)
            self.title.style().unpolish(self.title)
            self.title.style().polish(self.title)
            self.title.setFocus()
            return
        sd = self.s_date.date().toPython()
        ed = self.e_date.date().toPython()
        if ed < sd:
            ed = sd
        all_day = self.all_day.isChecked()
        if all_day:
            start: "date | datetime" = sd
            end: "date | datetime" = ed + timedelta(days=1)
        else:
            st = self.s_time.time()
            et = self.e_time.time()
            start = datetime.combine(sd, st).astimezone()
            end = datetime.combine(ed, et).astimezone()
            if end <= start:
                end = start + timedelta(hours=1)
        self.result_event = Event(
            id=self._id, gid=self._gid, title=title, notes=self.notes.toPlainText().strip(),
            start=start, end=end, all_day=all_day, remind=self.remind.currentData(), color=self._color,
        )
        self.accept()
