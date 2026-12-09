"""Room records backed by the existing REST API.

The original constructor performed an HTTP save. Network I/O now happens only in
async create()/save() so constructing a Room for display cannot create a record.
"""

import os

import httpx2 as httpx
from rich.console import Console

from backend.http_client import request_json, response_detail


class Room:
    def __init__(self, area_fk, room_type, description=None, id_pk=None):
        self.id_pk = id_pk
        self.area_fk = area_fk
        self.type = room_type
        self.description = description
        base_url = os.getenv("API_BASE_URL", "https://reg-app-backend.onrender.com").rstrip("/")
        self.url = f"{base_url}/rooms"
        self.json = self.to_json()

    @classmethod
    async def create(cls, area_fk, room_type, description=None):
        room = cls(area_fk, room_type, description)
        await room.save()
        return room

    def __str__(self):
        console = Console(color_system="truecolor")
        with console.capture() as capture:
            console.print_json(data=self.to_json())
        return capture.get()

    def to_json(self):
        return {"id_pk": self.id_pk, "area_fk": self.area_fk, "type": self.type, "description": self.description}

    async def refresh(self):
        if self.id_pk is None:
            raise ValueError("Cannot refresh a room without an ID.")
        record = await request_json("GET", f"{self.url}/{self.id_pk}")
        self.area_fk = record.get("area_fk")
        self.type = record.get("type")
        self.description = record.get("description")
        self.json = self.to_json()
        return record

    async def save(self):
        if self.area_fk is None:
            raise ValueError("area_fk is required.")
        if not isinstance(self.type, str) or not self.type.strip():
            raise ValueError("Room type is required.")
        self.type = self.type.strip()
        self.json = self.to_json()
        method = "POST" if self.id_pk is None else "PUT"
        url = self.url if self.id_pk is None else f"{self.url}/{self.id_pk}"
        try:
            record = await request_json(method, url, json=self.json)
        except httpx.HTTPError as error:
            raise RuntimeError(f"Room request failed: {response_detail(error)}") from error
        if self.id_pk is None and isinstance(record, dict):
            self.id_pk = record.get("id_pk")
        self.json = self.to_json()
        return record

    async def delete(self):
        if self.id_pk is None:
            raise ValueError("Cannot delete a room without an ID.")
        await request_json("DELETE", f"{self.url}/{self.id_pk}")
        return True
