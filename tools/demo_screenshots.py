"""Teste visual: abre o app sem tela (offscreen), cria eventos de exemplo e salva capturas.

    python tools/demo_screenshots.py <pasta_de_saida>
"""
import os
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ["AGENDA_FOFA_HOME"] = tempfile.mkdtemp(prefix="fofa_")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from PySide6.QtCore import QLocale
from PySide6.QtWidgets import QApplication

from app import theme
from app.alerts import AlertManager
from app.gcal import GoogleSync
from app.mainwindow import MainWindow
from app.paths import app_dir, data_dir
from app.sounds import SoundPlayer
from app.storage import Event, Storage, local_now, new_id
from app.sync import SyncManager
from app.widgets import EventDialog

out = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
out.mkdir(parents=True, exist_ok=True)

app = QApplication(sys.argv)
QLocale.setDefault(QLocale(QLocale.Portuguese, QLocale.Brazil))
folder = data_dir()
app.setStyleSheet(theme.style_with_arrow(folder))
st = Storage(folder / "agenda.db")
now = local_now()
today = now.date()


def at(day_offset, h, m=0):
    return datetime.combine(today + timedelta(days=day_offset), datetime.min.time()).replace(hour=h, minute=m).astimezone()


demo = [
    ("Dentista", at(0, 15), at(0, 16), "rosa", "Levar exames"),
    ("Almoço com a mãe", at(0, 12, 30), at(0, 14), "menta", ""),
    ("Reunião de equipe", at(1, 10), at(1, 11), "ceu", "Sala 3"),
    ("Aniversário da Lu 🎂", None, None, "amarelo", ""),
    ("Yoga", at(2, 18), at(2, 19), "lilas", ""),
    ("Pagar boleto", at(3, 9), at(3, 9, 30), "pessego", ""),
    ("Cinema", at(5, 20), at(5, 22), "rosa", ""),
    ("Consulta", at(5, 8), at(5, 9), "ceu", ""),
    ("Mercado", at(5, 11), at(5, 12), "menta", ""),
    ("Churrasco", at(5, 13), at(5, 17), "pessego", ""),
    ("Viagem", None, None, "lilas", ""),
]
for i, (title, s, e, color, notes) in enumerate(demo):
    if s is None:
        d = today + timedelta(days=4 if i == 3 else 8)
        end = d + timedelta(days=1 if i == 3 else 3)
        ev = Event(new_id(), title, d, end, all_day=True, color=color, remind=1440)
    else:
        ev = Event(new_id(), title, s, e, color=color, notes=notes)
    st.save(ev)

gsync = GoogleSync(st, folder, app_dir())
sync = SyncManager(gsync)
player = SoundPlayer(folder / "sounds", st)
alerts = AlertManager(st, player)
win = MainWindow(st, sync, player, lambda m: (theme.set_mode(m), app.setStyleSheet(theme.style_with_arrow(folder))))
win.show()
app.processEvents()
win.grab().save(str(out / "1_janela.png"))

# diálogo de novo evento
dlg = EventDialog(win, None, today)
dlg.title.setText("Café com a Ana")
dlg.show()
app.processEvents()
dlg.grab().save(str(out / "2_dialogo.png"))
dlg.close()

# dialog de edição
ev = st.events_on(today)[0]
dlg2 = EventDialog(win, ev)
dlg2.show()
app.processEvents()
dlg2.grab().save(str(out / "3_editar.png"))
dlg2.close()

# alerta (balãozinho)
alerts.test_alert()
app.processEvents()
alerts.toasts[0].grab().save(str(out / "4_alerta.png"))

# ícone da bandeja
theme.make_icon(today.day).pixmap(128, 128).save(str(out / "5_icone.png"))

# lógica de alertas: evento começando em 10 min deve disparar "pre"
for t in list(alerts.toasts):
    t.close()
soon = Event(new_id(), "Evento teste daqui a 10min", now + timedelta(minutes=10), now + timedelta(minutes=70), remind=10)
st.save(soon)
alerts.check()
print("toasts após check (esperado >=1):", len(alerts.toasts), [t.ev.title for t in alerts.toasts])
alerts.check()
print("toasts após 2º check (sem duplicar):", len(alerts.toasts))

# evento começando agora -> dispara "now"
ev_now = Event(new_id(), "Começando agora", now, now + timedelta(hours=1), remind=0)
st.save(ev_now)
alerts.check()
print("toasts com 'agora':", len(alerts.toasts), [t.ev.title for t in alerts.toasts])
# evento muito antigo não deve avisar
old = Event(new_id(), "Antigo", now - timedelta(hours=3), now - timedelta(hours=2), remind=0)
st.save(old)
before = len(alerts.toasts)
alerts.check()
print("evento antigo ignorado:", len(alerts.toasts) == before)

# sons gerados
print("sons:", sorted(p.name for p in (folder / "sounds").iterdir()))
print("OK")

# ---- modo escuro + diálogo de sons -----------------------------------------
from app.soundsdialog import SoundsDialog
win.toggle_theme()
for _ in range(4):
    app.processEvents()
win.grab().save(str(out / "6_janela_escura.png"))
dlg = EventDialog(win, None, today)
dlg.title.setText("Café com a Ana")
dlg.show(); app.processEvents()
dlg.grab().save(str(out / "7_dialogo_escuro.png")); dlg.close()
alerts.test_alert(); app.processEvents()
alerts.toasts[-1].grab().save(str(out / "8_alerta_escuro.png"))

# importar um som (gera um wav qualquer como se fosse do usuário)
import shutil
mine = Path(os.environ["AGENDA_FOFA_HOME"]) / "meu_toque.wav"
shutil.copy(player.files["now"], mine)
player.set_custom("pre", mine)
print("som importado:", player.display_name("pre"), "|", player.display_name("now"))
sd = SoundsDialog(win, player, st); sd.show(); app.processEvents()
sd.grab().save(str(out / "9_sons.png"))
player.play("pre")  # não pode dar erro mesmo sem placa de som
player.reset("pre")
print("após reset:", player.display_name("pre"))
print("OK2")
