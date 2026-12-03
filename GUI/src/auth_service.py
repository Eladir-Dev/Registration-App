"""Temporary in-memory authentication for the TriTerminal prototype.

This module is deliberately separate from Flet views. Demo passwords are stored in
memory only and are NOT production-safe. Replace MockAuthService with a Render REST
client when endpoints are available. Production must return a generic invalid-credentials
response, hash passwords on the server, issue a short-lived session/token, and authorize
every protected request on the backend. The frontend must never connect directly to Neon.
"""

from dataclasses import dataclass
from copy import deepcopy
import re

ADMIN_EMAIL = "admin@triterminal.test"
ADMIN_PASSWORD = "Admin123!"
PARTICIPANT_EMAIL = "alex.morgan@example.com"
PARTICIPANT_PASSWORD = "Participant123!"


@dataclass(frozen=True)
class AuthResult:
    user: dict | None = None
    error: str | None = None


class MockAuthService:
    """Session-only demo accounts; registration always creates participant accounts."""

    def __init__(self):
        self._accounts = {
            ADMIN_EMAIL: {
                "name": "TriTerminal Administrator",
                "email": ADMIN_EMAIL,
                "password": ADMIN_PASSWORD,
                "role": "admin",
            },
            PARTICIPANT_EMAIL: {
                "name": "Alex Morgan",
                "email": PARTICIPANT_EMAIL,
                "password": PARTICIPANT_PASSWORD,
                "role": "participant",
            },
        }

    def login(self, email: str, password: str, expected_role: str) -> AuthResult:
        normalized_email = (email or "").strip().lower()
        if not normalized_email or not password:
            return AuthResult(error="Please complete all required fields.")
        account = self._accounts.get(normalized_email)
        if account is None:
            return AuthResult(error="Account not found. Please register first.")
        if account["password"] != password:
            return AuthResult(error="Incorrect password.")
        if account["role"] != expected_role:
            if expected_role == "admin" and account["role"] == "participant":
                return AuthResult(error="Access denied. Administrator privileges required.\nPlease use the Participant Login.")
            if expected_role == "participant" and account["role"] == "admin":
                return AuthResult(error="Administrator accounts must use Administrator Login.")
            return AuthResult(error="Access denied.")
        return AuthResult(user={key: value for key, value in account.items() if key != "password"})

    def register_participant(
        self, name: str, email: str, password: str,
        staying_overnight: bool = False, accommodation: str = "",
    ) -> str | None:
        clean_name = (name or "").strip()
        normalized_email = (email or "").strip().lower()
        if not clean_name or not normalized_email or not password:
            return "Please complete all required fields."
        if len(clean_name) < 2 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized_email):
            return "Enter a valid full name and email address."
        if len(password) < 8:
            return "Password must be at least 8 characters."
        if normalized_email in self._accounts:
            return "An account with this email already exists."
        self._accounts[normalized_email] = {
            "name": clean_name,
            "email": normalized_email,
            "password": password,
            "role": "participant",
            "staying_overnight": bool(staying_overnight),
            "accommodation": (accommodation or "").strip(),
        }
        return None

    def account(self, email: str) -> dict | None:
        """Return a password-free account copy for participant enrollment setup."""
        value = self._accounts.get((email or "").strip().lower())
        return deepcopy({key: item for key, item in value.items() if key != "password"}) if value else None
