"""Gerencia a sincronização em segundo plano (thread) e avisa a interface."""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QTimer, Signal

from .gcal import GoogleDepsMissing, GoogleSync, MissingCredentials, NeedsLogin
from .storage import local_now


class SyncManager(QObject):
    # estado: disconnected | syncing | ok | error   +  texto
    status = Signal(str, str)
    changed = Signal()                 # dados locais mudaram (veio coisa nova do Google)
    needs_credentials = Signal(str)    # caminho onde o credentials.json deve ficar

    INTERVAL_MS = 2 * 60 * 1000

    def __init__(self, gsync: GoogleSync, parent=None):
        super().__init__(parent)
        self.gsync = gsync
        self._lock = threading.Lock()
        self._debounce = QTimer(self)
        self._debounce.setSingleShot(True)
        self._debounce.timeout.connect(self._start)
        self._periodic = QTimer(self)
        self._periodic.timeout.connect(self._start)
        self._periodic.start(self.INTERVAL_MS)
        self.state = "disconnected"

    # ---- API pública ------------------------------------------------------
    def start(self) -> None:
        if self.gsync.is_connected():
            self.request_sync(500)
        else:
            self._emit("disconnected", "Google não conectado")

    def request_sync(self, delay_ms: int = 3000) -> None:
        """Agenda uma sincronização (junta várias mudanças seguidas numa só)."""
        if self.gsync.is_connected():
            self._debounce.start(delay_ms)

    def connect_google(self) -> None:
        if not self.gsync.credentials_file():
            self.needs_credentials.emit(str(self.gsync.data_dir / "credentials.json"))
            return
        self._emit("syncing", "Abrindo o navegador para você entrar…")
        threading.Thread(target=self._run, args=(True,), daemon=True).start()

    def disconnect_google(self) -> None:
        self.gsync.disconnect()
        self.changed.emit()
        self._emit("disconnected", "Google não conectado")

    # ---- internos ---------------------------------------------------------
    def _emit(self, state: str, text: str) -> None:
        self.state = state
        self.status.emit(state, text)

    def _start(self) -> None:
        if not self.gsync.is_connected():
            return
        threading.Thread(target=self._run, args=(False,), daemon=True).start()

    def _run(self, interactive: bool) -> None:
        if not self._lock.acquire(blocking=False):
            return
        try:
            if interactive:
                self.gsync.connect()
            self._emit("syncing", "Sincronizando…")
            stats = self.gsync.sync()
            self._emit("ok", f"Sincronizado às {local_now():%H:%M}")
            if stats["baixados"] or stats["removidos"]:
                self.changed.emit()
        except NeedsLogin:
            self._emit("disconnected", "Entre de novo no Google")
        except MissingCredentials as e:
            self.needs_credentials.emit(str(e))
            self._emit("disconnected", "Falta o credentials.json")
        except GoogleDepsMissing:
            self._emit("error", "Faltam bibliotecas do Google (veja o README)")
        except Exception as e:  # sem internet, erro da API etc.
            msg = str(e).splitlines()[0][:80] if str(e) else e.__class__.__name__
            self._emit("error", f"Sem sincronizar: {msg}")
        finally:
            self._lock.release()
