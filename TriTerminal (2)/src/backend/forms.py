"""Registration form records and spreadsheet import operations."""

import logging
import os
from pathlib import Path
from textwrap import dedent

import httpx2 as httpx
from rich.console import Console
from openpyxl import load_workbook

from backend.http_client import request_json, response_detail
from backend.participant import Participant

logger = logging.getLogger(__name__)
CACHE_DIR = Path(__file__).resolve().parent / "cache"


class Forms:
    def __init__(self, user_fk, drive_url, data, id_pk=None, event_fk=None):
        self.id_pk = id_pk
        self.user_fk = user_fk
        self.event_fk = event_fk
        self.data = data
        self.drive_url = drive_url
        self.base_url = os.getenv("API_BASE_URL", "https://reg-app-backend.onrender.com").rstrip("/")
        self.url = f"{self.base_url}/forms"

    @classmethod
    async def create(cls, **kwargs):
        form = cls(**kwargs)
        await form.save()
        return form

    async def _request(self, method, url, **kwargs):
        try:
            return await request_json(method, url, **kwargs)
        except httpx.HTTPError as error:
            logger.error("Backend %s %s failed: %s", method, url, response_detail(error))
            raise

    def __str__(self):
        output = dedent(f"""\\
            id_pk: {self.id_pk}
            user_fk: {self.user_fk}
            event_fk: {self.event_fk}
            data: {self.data}
            drive_url: {self.drive_url}""")
        console = Console(color_system="truecolor")
        with console.capture() as capture:
            console.print_json(data=self.to_json())
        return f"{output}\\n{capture.get()}"

    async def refresh(self):
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")
        record = await self._request("GET", f"{self.url}/{self.id_pk}")
        self.user_fk = record.get("user_fk")
        self.event_fk = record.get("event_fk")
        self.data = record.get("data")
        self.drive_url = record.get("drive_url")
        return record

    async def save(self):
        payload = self.to_json()
        if self.id_pk is None:
            record = await self._request("POST", self.url, json=payload)
            if isinstance(record, dict):
                self.id_pk = record.get("id_pk")
        else:
            record = await self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)
        return record

    async def delete(self):
        if not self.id_pk:
            raise ValueError("Cannot delete: id_pk is missing.")
        await self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None

    async def get_app_email(self):
        record = await self._request("GET", f"{self.url}/app-email")
        return record.get("email") if record else None

    def to_json(self):
        return {
            "id_pk": self.id_pk,
            "user_fk": self.user_fk,
            "event_fk": self.event_fk,
            "data": self.data,
            "drive_url": self.drive_url,
        }

    async def create_participant(self):
        if self.event_fk is None:
            logger.warning("Cannot create participants: event_fk is missing.")
            return []
        participants = []
        for row in await self.get_all_rows():
            params = {
                "name": row.get(self.data.get("name")),
                "email": row.get(self.data.get("email")),
                "event_fk": self.event_fk,
            }
            try:
                record = await self._request("GET", f"{self.url}/email_name_search", params=params)
            except httpx.HTTPStatusError as error:
                if error.response is None or error.response.status_code != 404:
                    raise
                record = None
            if record:
                participant = await Participant.create(
                    name=record.get("name"), email=record.get("email"),
                    phone=record.get("phone"), user_fk=record.get("user_fk"),
                    room_fk=record.get("room_fk"), checkin=record.get("checkin"),
                    checkout=record.get("checkout"), extra_info=record.get("extra_info"),
                    id_pk=record.get("id_pk"), event_fk=self.event_fk,
                )
            else:
                participant = await Participant.create(
                    name=row.get(self.data.get("name")),
                    email=row.get(self.data.get("email")),
                    phone=row.get(self.data.get("phone")),
                    id_pk=None, event_fk=self.event_fk,
                )
            participants.append(participant)
        return participants

    async def _load_workbook(self):
        if not self.id_pk:
            raise ValueError("Cannot load workbook: id_pk is missing.")
        path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"
        if not path.exists():
            await self.download_excel_from_middleman(save_path=path)
        return load_workbook(path, data_only=True)

    async def get_by_name(self, name):
        workbook = await self._load_workbook()
        try:
            for row in workbook.active.iter_rows(min_row=2):
                row_data = {cell.column_letter: cell.value for cell in row}
                if row_data.get(self.data["name"]) == name:
                    return row_data
            return None
        finally:
            workbook.close()

    async def get_by_email(self, email):
        workbook = await self._load_workbook()
        try:
            for row in workbook.active.iter_rows(min_row=2):
                row_data = {cell.column_letter: cell.value for cell in row}
                if row_data.get(self.data["email"]) == email:
                    return row_data
            return None
        finally:
            workbook.close()

    async def get_all_rows(self):
        workbook = await self._load_workbook()
        try:
            return [
                {cell.column_letter: cell.value for cell in row}
                for row in workbook.active.iter_rows(min_row=2)
            ]
        finally:
            workbook.close()

    async def download_excel_from_middleman(self, save_path=None):
        if save_path is None:
            if not self.id_pk:
                raise ValueError("Cannot determine cache filename: id_pk is missing.")
            save_path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"
        target = Path(save_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        endpoint = f"{self.base_url}/download-excel"
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    endpoint, json={"link": self.drive_url}, timeout=120
                )
                response.raise_for_status()
            target.write_bytes(response.content)
            logger.info("Downloaded workbook to %s", target)
        except httpx.HTTPError as error:
            logger.error("Workbook download failed: %s", response_detail(error))
            raise
