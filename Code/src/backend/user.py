"""
======================General descriptions======================
Creation Date: 9/dic/2026
File: user.py
Created by: Eduardo J. Matos
Contributors:
    * Eduardo J. Matos
-----------------------------------------------------------------
Description:
This script contains the User class and its methods to
interface with the backend application.
======================Modification Info==========================
Last modification date: 9/dic/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * user.py created.
================================================================
"""

import logging
import os
from textwrap import dedent

import requests
from cryptography.fernet import Fernet
from rich.console import Console


logger = logging.getLogger(__name__)


def _get_fernet():
    key = os.getenv("USER_ENCRYPTION_KEY")
    if not key:
        raise RuntimeError(
            "USER_ENCRYPTION_KEY must be configured to encrypt or decrypt user passwords."
        )
    try:
        return Fernet(key.encode("ascii"))
    except (UnicodeEncodeError, ValueError) as err:
        raise ValueError("USER_ENCRYPTION_KEY must be a valid Fernet key.") from err


class User:
    """Represents a user and provides CRUD operations through the backend API."""

    _session = requests.Session()
    _console = Console(color_system="truecolor")

    def __init__(self, username, name, email, password, type="Participant", phone=None, role=None, id_pk=None):
        self.id_pk = id_pk
        self.username = username
        self.name = name
        self.email = email
        self.password = password
        self.type = type
        self.phone = phone
        self.role = role

        base_url = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
        self.url = f"{base_url}/users"

    @classmethod
    def create(cls, **kwargs):
        """Create a User instance and immediately save it to the backend."""
        user = cls(**kwargs)
        user.save()
        return user

    def _request(self, method, url, **kwargs):
        """Send an HTTP request, log failures, and return parsed JSON."""
        kwargs.setdefault("timeout", 120)
        try:
            response = self._session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else None
        except requests.exceptions.HTTPError as err:
            try:
                details = err.response.json()
            except (AttributeError, ValueError):
                details = err.response.text if err.response is not None else str(err)
            logger.error(
                "HTTP Error on %s %s: %s | Details: %s",
                method,
                url,
                err,
                details,
            )
            raise
        except requests.exceptions.RequestException as err:
            logger.error("Connection Error on %s %s: %s", method, url, err)
            raise

    def __str__(self):
        """Return a formatted string representation of the user."""
        output = dedent(
            f"""\
            id_pk: {self.id_pk}
            name: {self.name}
            email: {self.email}"""
        )

        with self._console.capture() as capture:
            self._console.print_json(data=self.to_json())

        return f"{output}\n{capture.get()}"

    def to_json(self):
        """Create a JSON-compatible representation of the user."""
        return {
            "username": self.username,
            "name": self.name,
            "email": self.email,
            "password": self.encode(self.password) if self.password is not None else None,
            "type": self.type,
            "phone": self.phone,
            "role": self.role,
        }

    @staticmethod
    def encode(value: str) -> str:
        """Encrypt a string using the configured Fernet key."""
        if not isinstance(value, str):
            raise TypeError("Only strings can be encrypted.")
        return _get_fernet().encrypt(value.encode("utf-8")).decode("ascii")

    @staticmethod
    def decode(value: str) -> str:
        """Decrypt a Fernet token and return its original string."""
        if not isinstance(value, str):
            raise TypeError("Only encrypted strings can be decrypted.")
        return _get_fernet().decrypt(value.encode("ascii")).decode("utf-8")
    
    def refresh(self):
        """Update this user with the latest record from the backend."""
        if self.id_pk is None:
            raise ValueError("Cannot refresh: id_pk is missing.")

        updated_record = self._request("GET", f"{self.url}/{self.id_pk}")
        if not isinstance(updated_record, dict):
            raise RuntimeError("The backend did not return a user record.")

        self.username = updated_record.get("username")
        self.name = updated_record.get("name")
        self.email = updated_record.get("email")
        encrypted_password = updated_record.get("password")
        if encrypted_password:
            self.password = self.decode(encrypted_password)
        self.type = updated_record.get("type")
        self.phone = updated_record.get("phone")
        self.role = updated_record.get("role")

        logger.info("Refresh successful: %s", updated_record)
        return updated_record

    def exists(self):
        """Check whether a matching user exists in the backend."""
        users = self._request("GET", self.url) or []
        target_email = (self.email or "").strip().lower()
        target_name = (self.name or "").strip().lower()

        return next(
            (
                u for u in users
                if (u.get("email") or "").strip().lower() == target_email
                and (u.get("name") or "").strip().lower() == target_name
            ),
            None,
        )

    def save(self):
        """Create or update this user in the backend."""
        payload = self.to_json()
        if self.id_pk is None:
            updated_record = self._request("POST", self.url, json=payload)
            if not isinstance(updated_record, dict) or updated_record.get("id_pk") is None:
                raise RuntimeError(
                    "The backend did not return a created user record with an ID. "
                    "The create request may have succeeded; reconcile it before retrying."
                )
            self.id_pk = updated_record["id_pk"]
        else:
            updated_record = self._request(
                "PUT",
                f"{self.url}/{self.id_pk}",
                json=payload,
            )

        logger.info("Save successful: %s", updated_record)
        return updated_record

    def delete(self):
        """Delete this user from the backend."""
        if self.id_pk is None:
            raise ValueError("Cannot delete: id_pk is missing.")

        self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None
        logger.info("Delete successful.")
