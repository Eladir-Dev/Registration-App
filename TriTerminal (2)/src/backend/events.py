"""Event records backed by the TriTerminal REST API."""

import datetime
import logging
import os
from textwrap import dedent

import httpx2 as httpx
from rich.console import Console

from backend.http_client import request_json, response_detail

logger = logging.getLogger(__name__)


class Events:
    def __init__(self, user_fk, start_date, end_date, created_date=None, location=None, name=None, id_pk=None):
        self.id_pk = id_pk
        self.user_fk = user_fk
        self.start_date = self._format_date(start_date)
        self.end_date = self._format_date(end_date)
        self.created_date = self._format_date(created_date if created_date is not None else datetime.datetime.now())
        self.location = location
        self.name = name
        base_url = os.getenv("API_BASE_URL", "https://reg-app-backend.onrender.com").rstrip("/")
        self.base_url = base_url
        self.url = f"{base_url}/events"

    @classmethod
    async def create(cls, **kwargs):
        event = cls(**kwargs)
        await event.save()
        return event

    async def _request(self, method, url, **kwargs):
        try:
            return await request_json(method, url, **kwargs)
        except httpx.HTTPError as error:
            logger.error("Backend %s %s failed: %s", method, url, response_detail(error))
            raise

    @staticmethod
    def _format_date(value):
        if isinstance(value, datetime.datetime):
            return value.date().isoformat()
        if isinstance(value, datetime.date):
            return value.isoformat()
        return value

    def __str__(self):
        output = dedent(f"""\\
            id_pk: {self.id_pk}
            user_fk: {self.user_fk}
            start_date: {self.start_date}
            end_date: {self.end_date}
            created_date: {self.created_date}
            location: {self.location}
            name: {self.name}""")
        console = Console(color_system="truecolor")
        with console.capture() as capture:
            console.print_json(data=self.to_json())
        return f"{output}\\n{capture.get()}"

    async def refresh(self):
        if self.id_pk is None:
            raise ValueError("Cannot refresh: id_pk is missing.")
        record = await self._request("GET", f"{self.url}/{self.id_pk}")
        self.user_fk = record.get("user_fk")
        self.start_date = self._format_date(record.get("start_date"))
        self.end_date = self._format_date(record.get("end_date"))
        self.created_date = self._format_date(record.get("created_date"))
        self.location = record.get("location")
        self.name = record.get("name")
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
        if self.id_pk is None:
            raise ValueError("Cannot delete: id_pk is missing.")
        await self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None

    def to_json(self):
        return {
            "id_pk": self.id_pk,
            "user_fk": self.user_fk,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "created_date": self.created_date,
            "location": self.location,
            "name": self.name,
        }
