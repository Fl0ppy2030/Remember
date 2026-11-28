"""Banco local (SQLite) + modelo de evento.

Regras de data:
- evento com horário  -> start/end são datetime com fuso (horário local)
- evento o dia todo   -> start/end são date, e end é EXCLUSIVO (igual ao Google)
"""
from __future__ import annotations

import sqlite3
import threading
import uuid
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path

COLORS = ["rosa", "lilas", "menta", "pessego", "ceu", "amarelo"]


def local_now() -> datetime:
    return datetime.now().astimezone()


@dataclass
class Event:
    id: str
    title: str
    start: "datetime | date"
    end: "datetime | date"
    all_day: bool = False
    notes: str = ""
    remind: int = 10  # minutos antes; 0 = na hora; -1 = sem lembrete
    color: str = "rosa"
    gid: "str | None" = None
    dirty: bool = False
    deleted: bool = False

    # ---- datas auxiliares -------------------------------------------------
    @property
    def first_day(self) -> date:
        if self.all_day:
            return self.start  # type: ignore[return-value]
        return self.start.astimezone().date()  # type: ignore[union-attr]

    @property
    def last_day(self) -> date:
        """Último dia (inclusivo) em que o evento aparece."""
        if self.all_day:
            last = self.end - timedelta(days=1)  # type: ignore[operator]
            return max(last, self.start)  # type: ignore[arg-type]
        end = self.end.astimezone()  # type: ignore[union-attr]
        start = self.start.astimezone()  # type: ignore[union-attr]
        if end <= start:
            return start.date()
        return (end - timedelta(microseconds=1)).date()

    def occurs_on(self, day: date) -> bool:
        return self.first_day <= day <= self.last_day

    @property
    def start_local(self) -> datetime:
        """Início como datetime local (dia todo = meia-noite)."""
        if self.all_day:
            return datetime.combine(self.start, time(0, 0)).astimezone()  # type: ignore[arg-type]
        return self.start.astimezone()  # type: ignore[union-attr]

    @property
    def end_local(self) -> datetime:
        if self.all_day:
            return datetime.combine(self.end, time(0, 0)).astimezone()  # type: ignore[arg-type]
        return self.end.astimezone()  # type: ignore[union-attr]

    def time_label(self) -> str:
        if self.all_day:
            return "Dia todo"
        s = self.start_local
        e = self.end_local
        if e <= s:
            return s.strftime("%H:%M")
        return f"{s:%H:%M} – {e:%H:%M}"


def new_id() -> str:
    return uuid.uuid4().hex


# ---- (de)serialização -----------------------------------------------------
def _ser(v: "datetime | date", all_day: bool) -> str:
    if all_day:
        d = v if isinstance(v, date) and not isinstance(v, datetime) else v.date()  # type: ignore[union-attr]
        return d.isoformat()
    return v.isoformat()  # type: ignore[union-attr]


def _de(s: str, all_day: bool) -> "datetime | date":
    if all_day:
        return date.fromisoformat(s[:10])
    dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.astimezone()
    return dt


SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    id TEXT PRIMARY KEY,
    gid TEXT,
    title TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    start TEXT NOT NULL,
    end TEXT NOT NULL,
    all_day INTEGER NOT NULL DEFAULT 0,
    remind INTEGER NOT NULL DEFAULT 10,
    color TEXT NOT NULL DEFAULT 'rosa',
    dirty INTEGER NOT NULL DEFAULT 0,
    deleted INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS idx_events_gid ON events(gid);
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);
CREATE TABLE IF NOT EXISTS fired (key TEXT PRIMARY KEY, at TEXT);
"""


class Storage:
    def __init__(self, path: Path):
        self.path = str(path)
        self._local = threading.local()
        c = self._conn()
        c.executescript(SCHEMA)
        c.commit()

    def _conn(self) -> sqlite3.Connection:
        c = getattr(self._local, "c", None)
        if c is None:
            c = sqlite3.connect(self.path, timeout=15)
            c.row_factory = sqlite3.Row
            try:
                c.execute("PRAGMA journal_mode=WAL")
            except sqlite3.DatabaseError:
                pass
            self._local.c = c
        return c

    # ---- conversão --------------------------------------------------------
    @staticmethod
    def _row(r: sqlite3.Row) -> Event:
        all_day = bool(r["all_day"])
        return Event(
            id=r["id"], gid=r["gid"], title=r["title"], notes=r["notes"],
            start=_de(r["start"], all_day), end=_de(r["end"], all_day),
            all_day=all_day, remind=r["remind"], color=r["color"],
            dirty=bool(r["dirty"]), deleted=bool(r["deleted"]),
        )

    def _write(self, ev: Event) -> None:
        c = self._conn()
        c.execute(
            "INSERT OR REPLACE INTO events (id,gid,title,notes,start,end,all_day,remind,color,dirty,deleted)"
            " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (ev.id, ev.gid, ev.title, ev.notes, _ser(ev.start, ev.all_day), _ser(ev.end, ev.all_day),
             int(ev.all_day), ev.remind, ev.color, int(ev.dirty), int(ev.deleted)),
        )
        c.commit()

    # ---- consultas --------------------------------------------------------
    def get(self, event_id: str) -> "Event | None":
        r = self._conn().execute("SELECT * FROM events WHERE id=?", (event_id,)).fetchone()
        return self._row(r) if r else None

    def by_gid(self, gid: str) -> "Event | None":
        r = self._conn().execute("SELECT * FROM events WHERE gid=?", (gid,)).fetchone()
        return self._row(r) if r else None

    def events_between(self, d0: date, d1: date) -> list[Event]:
        """Eventos que acontecem em algum dia de d0..d1 (inclusivo)."""
        rows = self._conn().execute("SELECT * FROM events WHERE deleted=0").fetchall()
        out = []
        for r in rows:
            try:
                ev = self._row(r)
            except ValueError:
                continue
            if ev.first_day <= d1 and ev.last_day >= d0:
                out.append(ev)
        out.sort(key=lambda e: (not e.all_day, e.start_local, e.title.lower()))
        return out

    def events_on(self, day: date) -> list[Event]:
        return self.events_between(day, day)

    def upcoming(self, after: datetime, days: int = 30, limit: int = 6) -> list[Event]:
        d0 = after.date()
        evs = [e for e in self.events_between(d0, d0 + timedelta(days=days))
               if (e.all_day and e.last_day >= d0) or (not e.all_day and e.end_local >= after)]
        evs.sort(key=lambda e: e.start_local)
        return evs[:limit]

    # ---- escrita (feita pelo usuário -> marca como "sujo" para sincronizar) ----
    def save(self, ev: Event) -> None:
        ev.dirty = True
        ev.deleted = False
        self._write(ev)

    def delete(self, event_id: str) -> None:
        ev = self.get(event_id)
        if not ev:
            return
        if ev.gid:
            ev.deleted = True
            ev.dirty = True
            self._write(ev)
        else:
            self.remove_local(event_id)

    # ---- usadas pela sincronização -------------------------------------
    def dirty_events(self) -> list[Event]:
        rows = self._conn().execute("SELECT * FROM events WHERE dirty=1 AND deleted=0").fetchall()
        return [self._row(r) for r in rows]

    def deleted_events(self) -> list[Event]:
        rows = self._conn().execute("SELECT * FROM events WHERE deleted=1").fetchall()
        return [self._row(r) for r in rows]

    def upsert_remote(self, ev: Event) -> None:
        ev.dirty = False
        ev.deleted = False
        self._write(ev)

    def mark_synced(self, event_id: str, gid: str) -> None:
        c = self._conn()
        c.execute("UPDATE events SET gid=?, dirty=0 WHERE id=?", (gid, event_id))
        c.commit()

    def remove_local(self, event_id: str) -> None:
        c = self._conn()
        c.execute("DELETE FROM events WHERE id=?", (event_id,))
        c.commit()

    def wipe_remote_flags(self) -> None:
        """Ao desconectar do Google: eventos viram só-locais."""
        c = self._conn()
        c.execute("DELETE FROM events WHERE deleted=1")
        c.execute("UPDATE events SET gid=NULL, dirty=0")
        c.commit()

    # ---- meta / alertas já disparados -----------------------------------
    def get_meta(self, key: str, default: "str | None" = None) -> "str | None":
        r = self._conn().execute("SELECT value FROM meta WHERE key=?", (key,)).fetchone()
        return r["value"] if r else default

    def set_meta(self, key: str, value: "str | None") -> None:
        c = self._conn()
        if value is None:
            c.execute("DELETE FROM meta WHERE key=?", (key,))
        else:
            c.execute("INSERT OR REPLACE INTO meta (key,value) VALUES (?,?)", (key, value))
        c.commit()

    def was_fired(self, key: str) -> bool:
        return self._conn().execute("SELECT 1 FROM fired WHERE key=?", (key,)).fetchone() is not None

    def mark_fired(self, key: str) -> None:
        c = self._conn()
        c.execute("INSERT OR REPLACE INTO fired (key, at) VALUES (?,?)", (key, local_now().isoformat()))
        c.commit()

    def prune_fired(self, days: int = 30) -> None:
        limit = (local_now() - timedelta(days=days)).isoformat()
        c = self._conn()
        c.execute("DELETE FROM fired WHERE at < ?", (limit,))
        c.commit()
