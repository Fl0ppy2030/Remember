"""Janela principal: calendário do mês + painel do dia."""
from __future__ import annotations

from datetime import date, timedelta

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (QFrame, QGridLayout, QHBoxLayout, QLabel, QMainWindow, QMenu, QPushButton,
                               QScrollArea, QVBoxLayout, QWidget)

from . import APP_NAME, theme
from .storage import Event, Storage, local_now
from .widgets import MESES, DayCell, EventCard, EventDialog, day_title

SEMANA = ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SÁB"]


def month_grid_start(year: int, month: int) -> date:
    first = date(year, month, 1)
    back = (first.weekday() + 1) % 7  # domingo = 0
    return first - timedelta(days=back)


class MainWindow(QMainWindow):
    def __init__(self, storage: Storage, sync, player=None, on_theme=None):
        super().__init__()
        self.storage = storage
        self.sync = sync
        self.player = player
        self.on_theme = on_theme
        self.quitting = False
        today = local_now().date()
        self.year, self.month = today.year, today.month
        self.selected = today

        self.setWindowTitle(APP_NAME)
        self.setWindowIcon(theme.make_icon(today.day))
        self.resize(1180, 740)
        self.setMinimumSize(980, 700)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_topbar())

        body = QHBoxLayout()
        body.setContentsMargins(18, 14, 18, 18)
        body.setSpacing(16)
        root.addLayout(body, 1)

        # calendário
        cal_col = QVBoxLayout()
        cal_col.setSpacing(6)
        head = QGridLayout()
        head.setHorizontalSpacing(6)
        for i, name in enumerate(SEMANA):
            l = QLabel(name)
            l.setObjectName("weekHeader")
            l.setAlignment(Qt.AlignCenter)
            head.addWidget(l, 0, i)
            head.setColumnStretch(i, 1)
        cal_col.addLayout(head)
        self.grid = QGridLayout()
        self.grid.setSpacing(6)
        for i in range(7):
            self.grid.setColumnStretch(i, 1)
        for r in range(6):
            self.grid.setRowStretch(r, 1)
        cal_col.addLayout(self.grid, 1)
        body.addLayout(cal_col, 1)

        body.addWidget(self._build_side())

        # atalhos
        QShortcut(QKeySequence("Ctrl+N"), self, activated=lambda: self.new_event(self.selected))
        QShortcut(QKeySequence("Ctrl+Left"), self, activated=lambda: self.shift_month(-1))
        QShortcut(QKeySequence("Ctrl+Right"), self, activated=lambda: self.shift_month(1))
        QShortcut(QKeySequence("Ctrl+T"), self, activated=self.go_today)
        QShortcut(QKeySequence("Esc"), self, activated=self.hide)

        sync.status.connect(self.on_sync_status)
        sync.changed.connect(self.refresh)
        self.on_sync_status(sync.state, "Google não conectado")

        # atualiza sozinho na virada do dia e a cada minuto (lista de "Em breve")
        self._tick = QTimer(self)
        self._tick.timeout.connect(self._minute_tick)
        self._tick.start(60_000)
        self._last_day = today

        self.refresh()

    # ---- construção --------------------------------------------------------
    def _build_topbar(self) -> QWidget:
        bar = QFrame()
        bar.setObjectName("topbar")
        bar.setFixedHeight(64)
        row = QHBoxLayout(bar)
        row.setContentsMargins(20, 0, 20, 0)
        row.setSpacing(10)

        title = QLabel("🌸 Agenda Fofa")
        title.setObjectName("appTitle")
        row.addWidget(title)
        row.addSpacing(24)

        prev = QPushButton("‹")
        prev.setObjectName("nav")
        prev.clicked.connect(lambda: self.shift_month(-1))
        nxt = QPushButton("›")
        nxt.setObjectName("nav")
        nxt.clicked.connect(lambda: self.shift_month(1))
        self.month_label = QLabel()
        self.month_label.setObjectName("monthTitle")
        self.month_label.setMinimumWidth(190)
        self.month_label.setAlignment(Qt.AlignCenter)
        today_btn = QPushButton("Hoje")
        today_btn.clicked.connect(self.go_today)
        row.addWidget(prev)
        row.addWidget(self.month_label)
        row.addWidget(nxt)
        row.addWidget(today_btn)
        row.addStretch()

        self.sync_label = QLabel()
        self.sync_label.setObjectName("syncLabel")
        self.sync_btn = QPushButton("☁  Conectar Google")
        self.sync_btn.clicked.connect(self._sync_clicked)
        new = QPushButton("＋  Novo")
        new.setObjectName("primary")
        new.clicked.connect(lambda: self.new_event(self.selected))
        self.theme_btn = QPushButton()
        self.theme_btn.setObjectName("nav")
        self.theme_btn.clicked.connect(self.toggle_theme)
        sounds_btn = QPushButton("🔔")
        sounds_btn.setObjectName("nav")
        sounds_btn.setToolTip("Sons de alerta")
        sounds_btn.clicked.connect(self.open_sounds)
        self._update_theme_btn()
        row.addWidget(self.sync_label)
        row.addWidget(self.sync_btn)
        row.addWidget(sounds_btn)
        row.addWidget(self.theme_btn)
        row.addWidget(new)
        return bar

    def _build_side(self) -> QWidget:
        side = QFrame()
        side.setObjectName("side")
        side.setFixedWidth(320)
        lay = QVBoxLayout(side)
        lay.setContentsMargins(18, 18, 18, 14)
        lay.setSpacing(4)
        self.side_title = QLabel()
        self.side_title.setObjectName("sideTitle")
        self.side_title.setWordWrap(True)
        self.side_sub = QLabel()
        self.side_sub.setObjectName("sideSub")
        lay.addWidget(self.side_title)
        lay.addWidget(self.side_sub)
        lay.addSpacing(8)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        inner = QWidget()
        inner.setStyleSheet("background: transparent;")
        self.side_lay = QVBoxLayout(inner)
        self.side_lay.setContentsMargins(0, 0, 4, 0)
        self.side_lay.setSpacing(8)
        scroll.setWidget(inner)
        lay.addWidget(scroll, 1)

        add = QPushButton("＋  Adicionar neste dia")
        add.clicked.connect(lambda: self.new_event(self.selected))
        lay.addWidget(add)
        return side

    # ---- atualização -------------------------------------------------------
    def refresh(self) -> None:
        self._build_month()
        self._build_side_list()

    def _build_month(self) -> None:
        while self.grid.count():
            w = self.grid.takeAt(0).widget()
            if w:
                w.setParent(None)
                w.deleteLater()
        self.month_label.setText(f"{MESES[self.month - 1].capitalize()} {self.year}")
        start = month_grid_start(self.year, self.month)
        end = start + timedelta(days=41)
        events = self.storage.events_between(start, end)
        today = local_now().date()
        for i in range(42):
            d = start + timedelta(days=i)
            day_events = [e for e in events if e.occurs_on(d)]
            cell = DayCell(d, day_events, today=(d == today), other=(d.month != self.month),
                           is_selected=(d == self.selected))
            cell.selected.connect(self.select_day)
            cell.new_here.connect(self.new_event)
            cell.open_event.connect(self.edit_event)
            self.grid.addWidget(cell, i // 7, i % 7)

    def _build_side_list(self) -> None:
        while self.side_lay.count():
            it = self.side_lay.takeAt(0)
            w = it.widget()
            if w:
                w.hide()
                w.setParent(None)
                w.deleteLater()
        d = self.selected
        today = local_now().date()
        self.side_title.setText(day_title(d))
        rel = {0: "Hoje", 1: "Amanhã", -1: "Ontem"}.get(( d - today).days)
        evs = self.storage.events_on(d)
        count = "nenhum compromisso" if not evs else (f"{len(evs)} compromisso" + ("s" if len(evs) > 1 else ""))
        self.side_sub.setText(f"{rel} · {count}" if rel else count)

        if not evs:
            e = QLabel("Dia livre! 🍃\nClique em “Adicionar neste dia” para marcar algo.")
            e.setObjectName("empty")
            e.setWordWrap(True)
            self.side_lay.addWidget(e)
        for ev in evs:
            card = EventCard(ev)
            card.clicked.connect(self.edit_event)
            self.side_lay.addWidget(card)

        upcoming = [u for u in self.storage.upcoming(local_now(), days=30, limit=6) if not u.occurs_on(d)]
        if upcoming:
            self.side_lay.addSpacing(10)
            lab = QLabel("EM BREVE")
            lab.setObjectName("sectionLabel")
            self.side_lay.addWidget(lab)
            for ev in upcoming:
                card = EventCard(ev, show_date=True)
                card.clicked.connect(self.edit_event)
                self.side_lay.addWidget(card)
        self.side_lay.addStretch()

    def _minute_tick(self) -> None:
        today = local_now().date()
        if today != self._last_day:
            self._last_day = today
            self.refresh()
        else:
            self._build_side_list()

    # ---- navegação ---------------------------------------------------------
    def shift_month(self, delta: int) -> None:
        m = self.month - 1 + delta
        self.year += m // 12
        self.month = m % 12 + 1
        self._build_month()

    def go_today(self) -> None:
        t = local_now().date()
        self.year, self.month, self.selected = t.year, t.month, t
        self.refresh()

    def select_day(self, d: date) -> None:
        self.selected = d
        if (d.year, d.month) != (self.year, self.month):
            self.year, self.month = d.year, d.month
        self.refresh()

    # ---- criar / editar ----------------------------------------------------
    def new_event(self, day: "date | None" = None) -> None:
        self.show_front()
        dlg = EventDialog(self, None, day or self.selected)
        if dlg.exec() and dlg.result_event:
            self.storage.save(dlg.result_event)
            self.selected = dlg.result_event.first_day
            self.year, self.month = self.selected.year, self.selected.month
            self.refresh()
            self.sync.request_sync()

    def edit_event(self, event_id: str) -> None:
        ev = self.storage.get(event_id)
        if not ev:
            return
        dlg = EventDialog(self, ev)
        if dlg.exec():
            if dlg.deleted:
                self.storage.delete(event_id)
            elif dlg.result_event:
                self.storage.save(dlg.result_event)
            self.refresh()
            self.sync.request_sync()

    # ---- sincronização -----------------------------------------------------
    def _sync_clicked(self) -> None:
        if self.sync.gsync.is_connected():
            menu = QMenu(self)
            menu.addAction("Sincronizar agora", lambda: self.sync.request_sync(0))
            menu.addSeparator()
            menu.addAction("Desconectar do Google", self.sync.disconnect_google)
            menu.exec(self.sync_btn.mapToGlobal(self.sync_btn.rect().bottomLeft()))
        else:
            self.sync.connect_google()

    def on_sync_status(self, state: str, text: str) -> None:
        icons = {"disconnected": "○", "syncing": "◐", "ok": "●", "error": "!"}
        self.sync_label.setText(f"{icons.get(state, '')}  {text}")
        if state == "disconnected":
            self.sync_btn.setText("☁  Conectar Google")
        else:
            self.sync_btn.setText("☁  Sincronização")

    # ---- tema e sons -------------------------------------------------------
    def _update_theme_btn(self) -> None:
        dark = theme.MODE == "dark"
        self.theme_btn.setText("☀" if dark else "🌙")
        self.theme_btn.setToolTip("Modo claro" if dark else "Modo escuro")

    def toggle_theme(self) -> None:
        new = "light" if theme.MODE == "dark" else "dark"
        self.storage.set_meta("theme", new)
        if self.on_theme:
            self.on_theme(new)
        self._update_theme_btn()
        self.refresh()

    def open_sounds(self) -> None:
        if not self.player:
            return
        from .soundsdialog import SoundsDialog

        self.show_front()
        SoundsDialog(self, self.player, self.storage).exec()

    # ---- janela / bandeja --------------------------------------------------
    def show_front(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def closeEvent(self, e):
        if self.quitting:
            e.accept()
        else:
            e.ignore()
            self.hide()
