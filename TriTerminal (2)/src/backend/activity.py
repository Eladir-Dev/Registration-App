"""Activity records backed by the TriTerminal REST API."""

import logging
import os
from textwrap import dedent

import httpx2 as httpx
from rich.console import Console

from backend.http_client import request_json, response_detail

logger = logging.getLogger(__name__)


class Activity:
    def __init__(self, area_fk=None, description=None, id_pk=None):
        self.id_pk = id_pk
        self.area_fk = area_fk
        self.description = description
        base_url = os.getenv("API_BASE_URL", "https://reg-app-backend.onrender.com").rstrip("/")
        self.url = f"{base_url}/activities"

    @classmethod
    async def create(cls, **kwargs):
        activity = cls(**kwargs)
        await activity.save()
        return activity

    async def _request(self, method, url, **kwargs):
        try:
            return await request_json(method, url, **kwargs)
        except httpx.HTTPError as error:
            logger.error("Backend %s %s failed: %s", method, url, response_detail(error))
            raise

    def __str__(self):
        output = dedent(f"""\\
            id_pk: {self.id_pk}
            area_fk: {self.area_fk}
            description: {self.description}""")
        with Console(color_system="truecolor").capture() as capture:
            Console(color_system="truecolor").print_json(data=self.to_json())
        return f"{output}\\n{capture.get()}"

    async def refresh(self):
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")
        record = await self._request("GET", f"{self.url}/{self.id_pk}")
        self.area_fk = record.get("area_fk")
        self.description = record.get("description")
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

    def to_json(self):
        return {"id_pk": self.id_pk, "area_fk": self.area_fk, "description": self.description}

    def get_description(self):
        return self.description

    def set_description(self, description):
        self.description = description
