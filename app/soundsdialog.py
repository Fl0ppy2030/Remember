"""Janelinha para escolher/importar os sons de alerta."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (QCheckBox, QDialog, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QVBoxLayout)

from .sounds import AUDIO_FILTER, SoundPlayer
from .storage import Storage

SLOTS = [
    ("pre", "⏰  Aviso antes do horário", "Toca um pouquinho antes do compromisso."),
    ("now", "🔔  Na hora do compromisso", "Toca quando o horário chega."),
]


class SoundsDialog(QDialog):
    def __init__(self, parent, player: SoundPlayer, storage: Storage):
        super().__init__(parent)
        self.player = player
        self.storage = storage
        self.setWindowTitle("Sons de alerta")
        self.setModal(True)
        self.setMinimumWidth(480)
        self.name_labels: dict[str, QLabel] = {}
        self.reset_btns: dict[str, QPushButton] = {}

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 18)
        root.setSpacing(10)
        head = QLabel("Sons de alerta 🎵")
        head.setObjectName("sideTitle")
        root.addWidget(head)
        hint = QLabel("Importe um arquivo de som seu (.wav, .mp3, .ogg…). Ele toca por até 20 segundos.")
        hint.setObjectName("sideSub")
        hint.setWordWrap(True)
        root.addWidget(hint)

        for kind, title, sub in SLOTS:
            card = QFrame()
            card.setObjectName("eventCard")
            lay = QVBoxLayout(card)
            lay.setContentsMargins(14, 12, 14, 12)
            lay.setSpacing(4)
            t = QLabel(title)
            t.setObjectName("cardTitle")
            s = QLabel(sub)
            s.setObjectName("cardTime")
            name = QLabel()
            name.setObjectName("cardTime")
            self.name_labels[kind] = name
            lay.addWidget(t)
            lay.addWidget(s)
            lay.addWidget(name)
            row = QHBoxLayout()
            row.setContentsMargins(0, 6, 0, 0)
            listen = QPushButton("▶  Ouvir")
            listen.clicked.connect(lambda _=False, k=kind: self.player.play(k))
            imp = QPushButton("Importar…")
            imp.clicked.connect(lambda _=False, k=kind: self._import(k))
            reset = QPushButton("Voltar ao padrão")
            reset.setObjectName("ghost")
            reset.clicked.connect(lambda _=False, k=kind: self._reset(k))
            self.reset_btns[kind] = reset
            row.addWidget(listen)
            row.addWidget(imp)
            row.addStretch()
            row.addWidget(reset)
            lay.addLayout(row)
            root.addWidget(card)

        self.mute = QCheckBox("Silenciar todos os sons")
        self.mute.setChecked(storage.get_meta("muted") == "1")
        self.mute.toggled.connect(lambda on: storage.set_meta("muted", "1" if on else "0"))
        root.addWidget(self.mute)

        done = QPushButton("Pronto")
        done.setObjectName("primary")
        done.setDefault(True)
        done.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(done)
        root.addLayout(row)
        self._refresh()

    def _refresh(self) -> None:
        for kind, _t, _s in SLOTS:
            self.name_labels[kind].setText("♪  " + self.player.display_name(kind))
            self.reset_btns[kind].setVisible(self.player.custom_path(kind) is not None)

    def _import(self, kind: str) -> None:
        start = str(Path.home() / "Music") if (Path.home() / "Music").exists() else str(Path.home())
        path, _ = QFileDialog.getOpenFileName(self, "Escolher som de alerta", start, AUDIO_FILTER)
        if not path:
            return
        try:
            self.player.set_custom(kind, Path(path))
        except (ValueError, OSError) as e:
            QMessageBox.warning(self, "Não deu certo", str(e))
            return
        self._refresh()
        self.player.play(kind)  # já toca pra você ouvir

    def _reset(self, kind: str) -> None:
        self.player.reset(kind)
        self._refresh()

    def done(self, r):
        self.player.stop()
        super().done(r)
