"""Alertas: som + balãozinho no canto da tela, perto do horário e na hora do evento."""
from __future__ import annotations

from datetime import datetime, time, timedelta

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QHBoxLayout, QLabel, QPushButton, QVBoxLayout,
                               QWidget)

from .sounds import SoundPlayer
from .storage import Event, Storage, local_now

GRACE = timedelta(minutes=10)   # se o PC estava desligado/dormindo, só avisa se for recente
SNOOZE_MIN = 5


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


def human_until(delta: timedelta) -> str:
    secs = int(delta.total_seconds())
    if secs <= 45:
        return "Agora!"
    mins = round(secs / 60)
    if mins < 60:
        return f"Daqui a {_plural(mins, 'minuto', 'minutos')}"
    hours, rest = divmod(mins, 60)
    if hours < 24:
        return f"Daqui a {_plural(hours, 'hora', 'horas')}" + (f" e {rest} min" if rest else "")
    days = round(hours / 24)
    return f"Daqui a {_plural(days, 'dia', 'dias')}"


class Toast(QWidget):
    closed = Signal(object)
    snoozed = Signal(object)
    dismissed = Signal()

    def __init__(self, ev: Event, kind: str, headline: str, ttl_s: int = 60):
        super().__init__(None, Qt.Tool | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.ev = ev
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_DeleteOnClose)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(14, 14, 14, 18)
        card = QFrame(self)
        card.setObjectName("toast")
        card.setFixedWidth(340)
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(28)
        shadow.setOffset(0, 6)
        shadow.setColor(Qt.GlobalColor.black)
        c = shadow.color()
        c.setAlpha(60)
        shadow.setColor(c)
        card.setGraphicsEffect(shadow)
        outer.addWidget(card)

        lay = QVBoxLayout(card)
        lay.setContentsMargins(18, 14, 18, 14)
        lay.setSpacing(4)
        icon = "🔔" if kind != "pre" else "⏰"
        title = QLabel(f"{icon}  {headline.upper()}")
        title.setObjectName("toastTitle")
        name = QLabel(ev.title)
        name.setObjectName("toastEvent")
        name.setWordWrap(True)
        when = QLabel(ev.time_label() if ev.all_day else f"{ev.start_local:%H:%M}")
        when.setObjectName("toastTime")
        lay.addWidget(title)
        lay.addWidget(name)
        lay.addWidget(when)
        row = QHBoxLayout()
        row.setContentsMargins(0, 8, 0, 0)
        row.addStretch()
        snooze = QPushButton(f"Soneca {SNOOZE_MIN} min")
        ok = QPushButton("Ok!")
        ok.setObjectName("primary")
        row.addWidget(snooze)
        row.addWidget(ok)
        lay.addLayout(row)

        ok.clicked.connect(self._dismiss)
        snooze.clicked.connect(self._snooze)
        QTimer.singleShot(ttl_s * 1000, self.close)

    def _dismiss(self) -> None:
        self.dismissed.emit()
        self.close()

    def _snooze(self) -> None:
        self.snoozed.emit(self.ev)
        self._dismiss()

    def mousePressEvent(self, e):  # clicar no balão fecha (e para o som)
        self._dismiss()

    def closeEvent(self, e):
        self.closed.emit(self)
        super().closeEvent(e)


class AlertManager(QObject):
    open_event = Signal(str)

    def __init__(self, storage: Storage, player: SoundPlayer, parent=None):
        super().__init__(parent)
        self.storage = storage
        self.player = player
        self.toasts: list[Toast] = []
        self.snoozes: list[tuple[datetime, str]] = []
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.check)
        self.timer.start(10_000)
        QTimer.singleShot(1500, self.check)

    @property
    def muted(self) -> bool:
        return self.storage.get_meta("muted") == "1"

    # ---- verificação periódica -------------------------------------------
    def check(self) -> None:
        now = local_now()
        today = now.date()
        for ev in self.storage.events_between(today - timedelta(days=1), today + timedelta(days=8)):
            if ev.remind < 0:
                continue
            self._check_event(ev, now)
        due = [s for s in self.snoozes if s[0] <= now]
        for item in due:
            self.snoozes.remove(item)
            ev = self.storage.get(item[1])
            if ev and not ev.deleted:
                self.fire(ev, "snooze", "Lembrete (soneca)")

    def _triggers(self, ev: Event) -> list[tuple[str, datetime]]:
        if ev.all_day:
            midnight = ev.start_local
            trig = []
            if ev.remind > 0:
                trig.append(("pre", midnight - timedelta(minutes=ev.remind)))
            trig.append(("now", datetime.combine(ev.start, time(9, 0)).astimezone()))  # type: ignore[arg-type]
            return trig
        trig = []
        if ev.remind > 0:
            trig.append(("pre", ev.start_local - timedelta(minutes=ev.remind)))
        trig.append(("now", ev.start_local))
        return trig

    def _check_event(self, ev: Event, now: datetime) -> None:
        due = []
        for kind, when in self._triggers(ev):
            key = f"{ev.id}|{ev.start_local.isoformat()}|{kind}"
            if self.storage.was_fired(key) or now < when:
                continue
            self.storage.mark_fired(key)
            if now - when <= GRACE:
                due.append((kind, when))
        if not due:
            return
        kind = "now" if any(k == "now" for k, _ in due) else "pre"
        if kind == "now":
            self.fire(ev, "now", "Agora!" if not ev.all_day else "Hoje")
        else:
            if ev.all_day:
                days = (ev.start - now.date()).days  # type: ignore[operator]
                head = "Amanhã" if days == 1 else ("Hoje" if days <= 0 else f"Em {days} dias")
            else:
                head = human_until(ev.start_local - now)
            self.fire(ev, "pre", head)

    # ---- disparo ----------------------------------------------------------
    def fire(self, ev: Event, kind: str, headline: str) -> None:
        if not self.muted:
            self.player.play("pre" if kind == "pre" else "now")
        toast = Toast(ev, kind, headline)
        toast.closed.connect(self._toast_closed)
        toast.snoozed.connect(self._snooze)
        toast.dismissed.connect(self.player.stop)
        self.toasts.append(toast)
        toast.show()
        self._layout_toasts()

    def test_alert(self) -> None:
        now = local_now()
        ev = Event(id="__test__", title="Testando seu alerta 🌸", start=now, end=now + timedelta(hours=1))
        self.fire(ev, "now", "Alerta de teste")

    def _snooze(self, ev: Event) -> None:
        self.snoozes.append((local_now() + timedelta(minutes=SNOOZE_MIN), ev.id))

    def _toast_closed(self, toast: Toast) -> None:
        if toast in self.toasts:
            self.toasts.remove(toast)
        self._layout_toasts()

    def _layout_toasts(self) -> None:
        screen = QGuiApplication.primaryScreen()
        if not screen:
            return
        area = screen.availableGeometry()
        y = area.bottom() - 6
        for t in reversed(self.toasts):
            t.adjustSize()
            y -= t.height()
            t.move(area.right() - t.width() - 6, y)
            y -= 2
