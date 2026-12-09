"""Participant records and attendance fields backed by the REST API."""

import logging
import os
from datetime import date, datetime
from textwrap import dedent

import httpx2 as httpx
from rich.console import Console

from backend.http_client import request_json, response_detail

logger = logging.getLogger(__name__)


class Participant:
    def __init__(
        self, event_fk, name, email, phone=None, user_fk=None, room_fk=None,
        checkin=None, checkout=None, extra_info=None, id_pk=None,
    ):
        self.id_pk = id_pk
        self.event_fk = event_fk
        self.user_fk = user_fk
        self.room_fk = room_fk
        self.name = name
        self.email = email
        self.phone = phone
        self.checkin = checkin
        self.checkout = checkout
        self.extra_info = extra_info
        base_url = os.getenv("API_BASE_URL", "https://reg-app-backend.onrender.com").rstrip("/")
        self.url = f"{base_url}/participants"

    @classmethod
    async def create(cls, **kwargs):
        participant = cls(**kwargs)
        await participant.save()
        return participant

    @staticmethod
    def _format_date(value):
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        return value

    async def _request(self, method, url, **kwargs):
        try:
            return await request_json(method, url, **kwargs)
        except httpx.HTTPError as error:
            logger.error("Backend %s %s failed: %s", method, url, response_detail(error))
            raise

    def __str__(self):
        output = dedent(f"""\\
            id_pk: {self.id_pk}
            event_fk: {self.event_fk}
            user_fk: {self.user_fk}
            room_fk: {self.room_fk}
            name: {self.name}
            email: {self.email}
            phone: {self.phone}
            checkin: {self.checkin}
            checkout: {self.checkout}
            extra_info: {self.extra_info}""")
        console = Console(color_system="truecolor")
        with console.capture() as capture:
            console.print_json(data=self.to_json())
        return f"{output}\\n{capture.get()}"

    async def refresh(self):
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")
        record = await self._request("GET", f"{self.url}/{self.id_pk}")
        self.event_fk = record.get("event_fk")
        self.user_fk = record.get("user_fk")
        self.room_fk = record.get("room_fk")
        self.name = record.get("name")
        self.email = record.get("email")
        self.phone = record.get("phone")
        self.checkin = record.get("checkin")
        self.checkout = record.get("checkout")
        self.extra_info = record.get("extra_info")
        return record

    def to_json(self):
        return {
            "id_pk": self.id_pk,
            "event_fk": self.event_fk,
            "user_fk": self.user_fk,
            "room_fk": self.room_fk,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "checkin": self._format_date(self.checkin),
            "checkout": self._format_date(self.checkout),
            "extra_info": self.extra_info,
        }

    async def exists(self):
        params = {"name": self.name, "email": self.email, "event_fk": self.event_fk}
        try:
            return await self._request("GET", self.url, params=params)
        except httpx.HTTPStatusError as error:
            if error.response is not None and error.response.status_code == 404:
                return None
            raise

    async def save(self):
        payload = self.to_json()
        if self.id_pk is None:
            record = await self._request("POST", self.url, json=payload)
            if isinstance(record, dict):
                self.id_pk = record.get("id_pk")
        else:
            record = await self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)
        return record

    async def add_participant_to_room(self, room_fk):
        old_fk = self.room_fk
        self.room_fk = room_fk
        try:
            await self.save()
        except httpx.HTTPError:
            self.room_fk = old_fk
            raise

    async def add_participant_to_event(self, event_fk):
        old_fk = self.event_fk
        self.event_fk = event_fk
        try:
            await self.save()
        except httpx.HTTPError:
            self.event_fk = old_fk
            raise

    async def remove_participant_from_room(self):
        old_fk = self.room_fk
        self.room_fk = None
        try:
            await self.save()
        except httpx.HTTPError:
            self.room_fk = old_fk
            raise

    async def remove_participant_from_event(self):
        old_fk = self.event_fk
        self.event_fk = None
        try:
            await self.save()
        except httpx.HTTPError:
            self.event_fk = old_fk
            raise

    async def mark_checkin(self):
        old_value = self.checkin
        self.checkin = datetime.now()
        try:
            await self.save()
        except httpx.HTTPError:
            self.checkin = old_value
            raise

    async def mark_checkout(self):
        old_value = self.checkout
        self.checkout = datetime.now()
        try:
            await self.save()
        except httpx.HTTPError:
            self.checkout = old_value
            raise

    async def delete(self):
        if not self.id_pk:
            raise ValueError("Cannot delete: id_pk is missing.")
        await self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None
