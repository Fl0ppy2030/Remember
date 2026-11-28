"""Sincronização com o Google Agenda (a agenda da Samsung sincroniza com a conta Google).

Fluxo de cada sincronização:
  1) envia pro Google o que foi criado/editado/apagado aqui no PC
  2) baixa do Google o que mudou (criado/editado/apagado no celular)
"""
from __future__ import annotations

import hashlib
import json
from datetime import date, datetime, timedelta
from pathlib import Path

from .storage import COLORS, Event, Storage, local_now, new_id

SCOPES = ["https://www.googleapis.com/auth/calendar.events"]
CAL_ID = "primary"

# nossas cores <-> colorId do Google
TO_GOOGLE = {"rosa": "4", "lilas": "1", "menta": "2", "pessego": "6", "ceu": "7", "amarelo": "5"}
FROM_GOOGLE = {v: k for k, v in TO_GOOGLE.items()}


class NeedsLogin(Exception):
    pass


class MissingCredentials(Exception):
    pass


class GoogleDepsMissing(Exception):
    pass


class GoogleSync:
    def __init__(self, storage: Storage, data_dir: Path, app_dir: Path):
        self.storage = storage
        self.data_dir = data_dir
        self.app_dir = app_dir
        self.token_file = data_dir / "token.json"

    # ---- arquivos ---------------------------------------------------------
    def credentials_file(self) -> "Path | None":
        for p in (self.data_dir / "credentials.json", self.app_dir / "credentials.json"):
            if p.exists():
                return p
        return None

    def is_connected(self) -> bool:
        return self.token_file.exists()

    # ---- login ------------------------------------------------------------
    def _service(self, interactive: bool = False):
        try:
            from google.auth.exceptions import RefreshError
            from google.auth.transport.requests import Request
            from google.oauth2.credentials import Credentials
            from googleapiclient.discovery import build
        except ImportError as e:  # pragma: no cover
            raise GoogleDepsMissing(str(e))

        creds = None
        if self.token_file.exists():
            try:
                creds = Credentials.from_authorized_user_file(str(self.token_file), SCOPES)
            except Exception:
                creds = None
        if creds and creds.expired and creds.refresh_token:
            try:
                creds.refresh(Request())
                self.token_file.write_text(creds.to_json())
            except RefreshError:
                creds = None
                self.token_file.unlink(missing_ok=True)
        if not creds or not creds.valid:
            if not interactive:
                raise NeedsLogin()
            cred_file = self.credentials_file()
            if not cred_file:
                raise MissingCredentials(str(self.data_dir / "credentials.json"))
            from google_auth_oauthlib.flow import InstalledAppFlow

            flow = InstalledAppFlow.from_client_secrets_file(str(cred_file), SCOPES)
            creds = flow.run_local_server(
                port=0,
                prompt="consent",
                authorization_prompt_message="",
                success_message="Tudo certo! Pode fechar esta aba e voltar para a Agenda Fofa 🌸",
            )
            self.token_file.write_text(creds.to_json())
        return build("calendar", "v3", credentials=creds, cache_discovery=False)

    def connect(self) -> None:
        self._service(interactive=True)

    def disconnect(self) -> None:
        self.token_file.unlink(missing_ok=True)
        self.storage.set_meta("sync_token", None)
        self.storage.set_meta("last_full_sync", None)
        self.storage.wipe_remote_flags()

    # ---- sincronização ----------------------------------------------------
    def sync(self) -> dict:
        from googleapiclient.errors import HttpError

        service = self._service(interactive=False)
        stats = {"enviados": 0, "baixados": 0, "removidos": 0}
        self._push(service, stats, HttpError)
        self._pull(service, stats, HttpError)
        return stats

    # ---- PC -> Google -----------------------------------------------------
    def _push(self, service, stats: dict, HttpError) -> None:
        for ev in self.storage.deleted_events():
            if ev.gid:
                try:
                    service.events().delete(calendarId=CAL_ID, eventId=ev.gid).execute()
                except HttpError as e:
                    if e.resp.status not in (404, 410):
                        raise
            self.storage.remove_local(ev.id)
            stats["enviados"] += 1

        for ev in self.storage.dirty_events():
            body = self._to_body(ev)
            if ev.gid:
                try:
                    res = service.events().patch(calendarId=CAL_ID, eventId=ev.gid, body=body).execute()
                except HttpError as e:
                    if e.resp.status in (404, 410):  # foi apagado no Google: recria
                        res = service.events().insert(calendarId=CAL_ID, body=body).execute()
                    else:
                        raise
            else:
                res = service.events().insert(calendarId=CAL_ID, body=body).execute()
            self.storage.mark_synced(ev.id, res["id"])
            stats["enviados"] += 1

    @staticmethod
    def _to_body(ev: Event) -> dict:
        if ev.all_day:
            start = {"date": ev.start.isoformat(), "dateTime": None}  # type: ignore[union-attr]
            end = {"date": ev.end.isoformat(), "dateTime": None}  # type: ignore[union-attr]
        else:
            start = {"dateTime": ev.start.isoformat(), "date": None}  # type: ignore[union-attr]
            end = {"dateTime": ev.end.isoformat(), "date": None}  # type: ignore[union-attr]
        overrides = [{"method": "popup", "minutes": ev.remind}] if ev.remind >= 0 else []
        return {
            "summary": ev.title,
            "description": ev.notes,
            "start": start,
            "end": end,
            "colorId": TO_GOOGLE.get(ev.color, "4"),
            "reminders": {"useDefault": False, "overrides": overrides},
        }

    # ---- Google -> PC -----------------------------------------------------
    def _pull(self, service, stats: dict, HttpError) -> None:
        now = local_now()
        last_full = self.storage.get_meta("last_full_sync")
        if last_full:
            try:
                if now - datetime.fromisoformat(last_full) > timedelta(days=30):
                    self.storage.set_meta("sync_token", None)
            except ValueError:
                self.storage.set_meta("sync_token", None)

        for attempt in range(2):
            token = self.storage.get_meta("sync_token")
            params = dict(calendarId=CAL_ID, singleEvents=True, showDeleted=True, maxResults=250)
            if token:
                params["syncToken"] = token
            else:
                params["timeMin"] = (now - timedelta(days=90)).isoformat()
                params["timeMax"] = (now + timedelta(days=730)).isoformat()
            try:
                self._pull_pages(service, params, stats)
                if not token:
                    self.storage.set_meta("last_full_sync", now.isoformat())
                return
            except HttpError as e:
                if e.resp.status == 410 and attempt == 0:  # token vencido -> começa do zero
                    self.storage.set_meta("sync_token", None)
                    continue
                raise

    def _pull_pages(self, service, params: dict, stats: dict) -> None:
        page_token = None
        while True:
            if page_token:
                params["pageToken"] = page_token
            res = service.events().list(**params).execute()
            for item in res.get("items", []):
                self._apply_item(item, stats)
            page_token = res.get("nextPageToken")
            if not page_token:
                nxt = res.get("nextSyncToken")
                if nxt:
                    self.storage.set_meta("sync_token", nxt)
                return

    def _apply_item(self, item: dict, stats: dict) -> None:
        gid = item.get("id")
        if not gid:
            return
        local = self.storage.by_gid(gid)
        if item.get("status") == "cancelled":
            if local and not local.dirty:
                self.storage.remove_local(local.id)
                stats["removidos"] += 1
            return
        if local and (local.dirty or local.deleted):
            return  # mudança local pendente vence; será enviada no próximo ciclo
        ev = self._from_item(item, local.id if local else new_id())
        if ev:
            self.storage.upsert_remote(ev)
            stats["baixados"] += 1

    @staticmethod
    def _from_item(item: dict, local_id: str) -> "Event | None":
        s, e = item.get("start", {}), item.get("end", {})
        try:
            if s.get("date"):
                all_day = True
                start = date.fromisoformat(s["date"])
                end = date.fromisoformat(e.get("date") or s["date"])
                if end <= start:
                    end = start + timedelta(days=1)
            elif s.get("dateTime"):
                all_day = False
                start = datetime.fromisoformat(s["dateTime"].replace("Z", "+00:00")).astimezone()
                end = datetime.fromisoformat((e.get("dateTime") or s["dateTime"]).replace("Z", "+00:00")).astimezone()
            else:
                return None
        except ValueError:
            return None

        rem = item.get("reminders", {})
        if rem.get("useDefault", True) and not rem.get("overrides"):
            remind = 10
        else:
            pops = [o["minutes"] for o in rem.get("overrides", []) if o.get("method") == "popup"]
            remind = min(pops) if pops else -1

        color = FROM_GOOGLE.get(item.get("colorId", ""))
        if not color:  # sem cor definida: escolhe uma estável pelo id, pra agenda ficar colorida
            color = COLORS[int(hashlib.md5(item["id"].encode()).hexdigest(), 16) % len(COLORS)]

        return Event(
            id=local_id, gid=item["id"], title=item.get("summary") or "(sem título)",
            notes=item.get("description") or "", start=start, end=end, all_day=all_day,
            remind=remind, color=color,
        )
