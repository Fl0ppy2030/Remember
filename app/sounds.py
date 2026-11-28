"""Sons de alerta. Os arquivos .wav são gerados no primeiro uso (sininhos suaves)."""
from __future__ import annotations

import math
import shutil
import struct
import sys
import wave
from pathlib import Path

RATE = 44100


def _bell(freq: float, dur: float = 1.4, vol: float = 0.5) -> list[float]:
    n = int(RATE * dur)
    out = []
    partials = [(1.0, 1.0, 3.2), (2.76, 0.35, 5.0), (5.4, 0.12, 8.0)]  # (múltiplo, volume, decaimento)
    for i in range(n):
        t = i / RATE
        v = 0.0
        for mult, amp, decay in partials:
            v += amp * math.sin(2 * math.pi * freq * mult * t) * math.exp(-decay * t)
        attack = min(1.0, t / 0.004)
        out.append(v * attack * vol)
    return out


def _mix(total: float, notes: list[tuple[float, float]]) -> list[float]:
    """notes: (frequência, instante em segundos)."""
    buf = [0.0] * int(RATE * total)
    for freq, at in notes:
        start = int(RATE * at)
        for i, s in enumerate(_bell(freq)):
            if start + i >= len(buf):
                break
            buf[start + i] += s
    peak = max(1e-9, max(abs(x) for x in buf))
    return [x / max(1.0, peak / 0.85) for x in buf]


def _write(path: Path, samples: list[float]) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(struct.pack("<h", int(max(-1, min(1, s)) * 32767)) for s in samples))


C6, E6, G6, C7, G5, A5 = 1046.5, 1318.5, 1568.0, 2093.0, 783.99, 880.0


def ensure_sounds(folder: Path) -> dict[str, Path]:
    folder.mkdir(parents=True, exist_ok=True)
    files = {
        # "perto": dois sininhos delicados
        "pre": (folder / "perto.wav", 2.2, [(E6, 0.0), (G6, 0.28)]),
        # "agora": arpejo alegre, tocado duas vezes
        "now": (folder / "agora.wav", 3.6,
                [(G5, 0.0), (C6, 0.16), (E6, 0.32), (G6, 0.48), (G5, 1.5), (C6, 1.66), (E6, 1.82), (C7, 1.98)]),
    }
    out = {}
    for key, (path, total, notes) in files.items():
        if not path.exists():
            _write(path, _mix(total, notes))
        out[key] = path
    return out


AUDIO_FILTER = "Sons (*.wav *.mp3 *.ogg *.flac *.m4a *.aac *.wma);;Todos os arquivos (*.*)"
MAX_BYTES = 20 * 1024 * 1024
CAP_MS = 20_000  # sons importados param sozinhos depois de 20 s


class SoundPlayer:
    """Toca os sons de alerta. Cada tipo ("pre" = perto do horário, "now" = na hora) pode ter um som
    importado pela pessoa; sem isso, toca o sininho padrão."""

    def __init__(self, folder: Path, storage=None):
        self.folder = folder
        self.storage = storage
        self.files = ensure_sounds(folder)
        self._effects: dict = {}
        self._media = None
        self._audio = None
        self._cap = None
        self._current = None  # (kind, caminho) do som importado que está tocando

    # ---- sons importados --------------------------------------------------
    @staticmethod
    def _norm(kind: str) -> str:
        return "pre" if kind == "pre" else "now"

    def custom_path(self, kind: str) -> "Path | None":
        if not self.storage:
            return None
        name = self.storage.get_meta(f"sound_{self._norm(kind)}")
        if name:
            p = self.folder / name
            if p.exists():
                return p
        return None

    def display_name(self, kind: str) -> str:
        if self.custom_path(kind) and self.storage:
            return self.storage.get_meta(f"sound_{self._norm(kind)}_label") or "Som importado"
        return "Sininho padrão"

    def set_custom(self, kind: str, src: Path) -> None:
        kind = self._norm(kind)
        src = Path(src)
        if not src.is_file():
            raise ValueError("Arquivo não encontrado.")
        if src.stat().st_size > MAX_BYTES:
            raise ValueError("Arquivo muito grande (máximo 20 MB).")
        self.stop()
        self._remove_custom_files(kind)
        dest = self.folder / f"custom_{kind}{src.suffix.lower()}"
        shutil.copy2(src, dest)
        self.storage.set_meta(f"sound_{kind}", dest.name)
        self.storage.set_meta(f"sound_{kind}_label", src.name)

    def reset(self, kind: str) -> None:
        kind = self._norm(kind)
        self.stop()
        self._remove_custom_files(kind)
        self.storage.set_meta(f"sound_{kind}", None)
        self.storage.set_meta(f"sound_{kind}_label", None)

    def _remove_custom_files(self, kind: str) -> None:
        for f in self.folder.glob(f"custom_{kind}.*"):
            try:
                f.unlink()
            except OSError:
                pass

    # ---- tocar / parar ----------------------------------------------------
    def play(self, kind: str) -> None:
        kind = self._norm(kind)
        custom = self.custom_path(kind)
        if custom:
            if self._play_custom(kind, custom):
                return
        self._play_default(kind)

    def stop(self) -> None:
        self._current = None
        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(None, winsound.SND_PURGE)
            except Exception:
                pass
        for eff in self._effects.values():
            try:
                eff.stop()
            except Exception:
                pass
        if self._media is not None:
            self._media.stop()
        if self._cap is not None:
            self._cap.stop()

    def _play_custom(self, kind: str, path: Path) -> bool:
        try:
            from PySide6.QtCore import QTimer, QUrl
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer

            self.stop()
            if self._media is None:
                self._audio = QAudioOutput()
                self._audio.setVolume(0.9)
                self._media = QMediaPlayer()
                self._media.setAudioOutput(self._audio)
                self._media.errorOccurred.connect(self._on_media_error)
                self._cap = QTimer()
                self._cap.setSingleShot(True)
                self._cap.timeout.connect(self.stop)
            self._current = (kind, path)
            self._media.setSource(QUrl.fromLocalFile(str(path)))
            self._media.play()
            self._cap.start(CAP_MS)
            return True
        except Exception:
            return False

    def _on_media_error(self, *_args) -> None:
        # formato que o sistema não toca: cai no sininho padrão
        cur, self._current = self._current, None
        if cur:
            self._play_default(cur[0])

    def _play_default(self, kind: str) -> None:
        path = self.files[kind]
        if sys.platform == "win32":
            try:
                import winsound

                winsound.PlaySound(str(path), winsound.SND_FILENAME | winsound.SND_ASYNC)
                return
            except Exception:
                pass
        try:
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect

            eff = self._effects.get(path)
            if eff is None:
                eff = QSoundEffect()
                eff.setSource(QUrl.fromLocalFile(str(path)))
                eff.setVolume(0.9)
                self._effects[path] = eff
            eff.play()
        except Exception:
            from PySide6.QtWidgets import QApplication

            QApplication.beep()
