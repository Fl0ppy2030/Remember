"""Agenda Fofa — ponto de entrada.

  python main.py               abre a janela
  python main.py --background  inicia só na bandeja (é assim que roda ao ligar o PC)
"""
import sys

from PySide6.QtCore import QLocale, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from app import APP_ID, APP_NAME, autostart, theme
from app.alerts import AlertManager
from app.gcal import GoogleSync
from app.mainwindow import MainWindow
from app.paths import app_dir, data_dir
from app.sounds import SoundPlayer
from app.storage import Storage, local_now
from app.sync import SyncManager

SOCKET_NAME = f"{APP_ID}-single-instance"


def already_running() -> bool:
    """Se já tem uma Agenda Fofa aberta, pede pra ela aparecer e sai."""
    sock = QLocalSocket()
    sock.connectToServer(SOCKET_NAME)
    if sock.waitForConnected(300):
        sock.write(b"show")
        sock.flush()
        sock.waitForBytesWritten(300)
        sock.disconnectFromServer()
        return True
    return False


def main() -> int:
    background = "--background" in sys.argv
    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"{APP_ID}.App")
        except Exception:
            pass

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(False)  # fechar a janela = esconder na bandeja
    QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
    if already_running():
        return 0

    folder = data_dir()
    storage = Storage(folder / "agenda.db")

    def apply_theme(mode: str) -> None:
        theme.set_mode(mode)
        app.setStyleSheet(theme.style_with_arrow(folder))

    apply_theme(storage.get_meta("theme", "light"))
    storage.prune_fired()
    gsync = GoogleSync(storage, folder, app_dir())
    sync = SyncManager(gsync)
    player = SoundPlayer(folder / "sounds", storage)
    alerts = AlertManager(storage, player)
    win = MainWindow(storage, sync, player, apply_theme)
    app.setWindowIcon(theme.make_icon(local_now().day))

    # só uma instância: a segunda pede pra primeira aparecer
    server = QLocalServer()
    QLocalServer.removeServer(SOCKET_NAME)
    server.listen(SOCKET_NAME)

    def on_connection():
        conn = server.nextPendingConnection()
        if conn:
            conn.waitForReadyRead(200)
            conn.disconnectFromServer()
        win.show_front()

    server.newConnection.connect(on_connection)

    # ---- bandeja do sistema -------------------------------------------------
    tray = QSystemTrayIcon(theme.make_icon(local_now().day), app)
    tray.setToolTip(APP_NAME)
    menu = QMenu()
    menu.addAction("Abrir agenda", win.show_front)
    menu.addAction("Novo compromisso", win.new_event)
    menu.addAction("Sincronizar agora", lambda: sync.request_sync(0))
    menu.addSeparator()
    mute = menu.addAction("Silenciar sons")
    mute.setCheckable(True)
    mute.setChecked(alerts.muted)
    mute.toggled.connect(lambda on: storage.set_meta("muted", "1" if on else "0"))
    auto = menu.addAction("Iniciar com o computador")
    auto.setCheckable(True)
    auto.setChecked(autostart.is_enabled())
    auto.toggled.connect(lambda on: autostart.set_enabled(on))
    menu.addAction("Sons de alerta…", win.open_sounds)
    menu.addAction("Testar alerta", alerts.test_alert)

    def sync_menu_checks():  # o "silenciar" também pode ser mudado na janela de sons
        mute.blockSignals(True)
        mute.setChecked(alerts.muted)
        mute.blockSignals(False)

    menu.aboutToShow.connect(sync_menu_checks)
    menu.addSeparator()

    def quit_app():
        win.quitting = True
        tray.hide()
        app.quit()

    menu.addAction("Sair", quit_app)
    tray.setContextMenu(menu)

    def on_tray(reason):
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            if win.isVisible() and not win.isMinimized():
                win.hide()
            else:
                win.show_front()

    tray.activated.connect(on_tray)
    tray.show()

    # o ícone mostra o número do dia de hoje
    icon_timer = QTimer()
    icon_timer.timeout.connect(lambda: tray.setIcon(theme.make_icon(local_now().day)))
    icon_timer.start(10 * 60 * 1000)

    # ---- Google -------------------------------------------------------------
    def need_credentials(path: str):
        box = QMessageBox(win)
        box.setWindowTitle("Falta um arquivinho")
        box.setText("Para conectar ao Google Agenda, coloque o arquivo credentials.json nesta pasta:")
        box.setInformativeText(f"{path}\n\nO passo a passo (leva uns 5 minutos, só uma vez) está no README.")
        open_btn = box.addButton("Abrir a pasta", QMessageBox.AcceptRole)
        box.addButton("Fechar", QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is open_btn:
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    sync.needs_credentials.connect(need_credentials)

    # ---- primeira vez: já liga o início automático ----------------------------
    if storage.get_meta("first_run_done") != "1":
        storage.set_meta("first_run_done", "1")
        try:
            autostart.set_enabled(True)
            auto.setChecked(True)
        except Exception:
            pass
        background = False  # na primeira vez mostra a janela

    if not background:
        win.show_front()
    else:
        tray.showMessage(APP_NAME, "Estou aqui no cantinho, de olho nos seus compromissos 🌸",
                         QSystemTrayIcon.Information, 4000)

    sync.start()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
