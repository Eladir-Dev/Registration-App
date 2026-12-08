"""Development-only local authentication for TriTerminal testing.

This service is intentionally separate from the Render domain clients. It stores
local account records in SharedPreferences and must not be used in production.
Passwords are salted and hashed for the local prototype; production password
verification, roles, and authorization must remain server-side.
"""

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import hmac
import json
import re
import secrets


LOCAL_ACCOUNTS_KEY = "triterminal.dev_auth.accounts.v1"
ADMIN_EMAIL = "admin@triterminal.test"
ADMIN_PASSWORD = "Admin123!"
PARTICIPANT_EMAIL = "participant@triterminal.test"
PARTICIPANT_PASSWORD = "User123!"


@dataclass(frozen=True)
class AuthResult:
    user: dict | None = None
    error: str | None = None


class LocalAuthService:
    """Local-only account store for development and demonstration builds."""

    def __init__(self, preferences):
        self._preferences = preferences
        self._accounts: dict[str, dict] = {}

    @staticmethod
    def _password_hash(password: str, salt: str) -> str:
        """Compute PBKDF2-HMAC-SHA256 without hashlib's optional native helper.

        This RFC 8018 implementation works in Pyodide, where
        ``hashlib.pbkdf2_hmac`` may not be provided. Its output matches the
        standard helper for the same password, salt, and iteration count, so
        existing temporary account hashes remain valid.
        """
        iterations = 80_000
        key = password.encode("utf-8")
        salt_bytes = salt.encode("utf-8")
        block = salt_bytes + b"\x00\x00\x00\x01"  # PBKDF2 block index 1 (32-bit big-endian)
        current = hmac.new(key, block, hashlib.sha256).digest()
        accumulator = bytearray(current)

        for _ in range(1, iterations):
            current = hmac.new(key, current, hashlib.sha256).digest()
            for index, value in enumerate(current):
                accumulator[index] ^= value

        return bytes(accumulator).hex()

    @classmethod
    def _make_account(cls, name, email, password, role, **extra):
        salt = secrets.token_hex(16)
        return {
            "name": name,
            "email": email,
            "role": role,
            "salt": salt,
            "password_hash": cls._password_hash(password, salt),
            **extra,
        }

    async def initialize(self):
        """Load persisted accounts and seed the two requested dev accounts once."""
        raw = await self._preferences.get(LOCAL_ACCOUNTS_KEY)
        if isinstance(raw, str):
            try:
                decoded = json.loads(raw)
                if isinstance(decoded, dict):
                    self._accounts = decoded
            except json.JSONDecodeError:
                self._accounts = {}

        changed = False
        demos = (
            (ADMIN_EMAIL, "TriTerminal Administrator", ADMIN_PASSWORD, "admin"),
            (PARTICIPANT_EMAIL, "TriTerminal Participant", PARTICIPANT_PASSWORD, "participant"),
        )
        for email, name, password, role in demos:
            existing = self._accounts.get(email)
            password_matches = False
            if isinstance(existing, dict) and existing.get("salt") and existing.get("password_hash"):
                candidate = self._password_hash(password, existing["salt"])
                password_matches = hmac.compare_digest(candidate, existing["password_hash"])
            if (
                not isinstance(existing, dict)
                or existing.get("role") != role
                or not password_matches
            ):
                # Keep the demonstration credentials and their roles deterministic.
                self._accounts[email] = self._make_account(name, email, password, role)
                changed = True
        if changed or raw is None:
            await self._persist()

    async def _persist(self):
        await self._preferences.set(LOCAL_ACCOUNTS_KEY, json.dumps(self._accounts))

    def login(self, email: str, password: str, expected_role: str) -> AuthResult:
        normalized = (email or "").strip().lower()
        if not normalized or not password:
            return AuthResult(error="Please complete all fields.")
        account = self._accounts.get(normalized)
        if account is None:
            return AuthResult(error="Account not found. Please register first.")
        candidate = self._password_hash(password, account["salt"])
        if not hmac.compare_digest(candidate, account["password_hash"]):
            return AuthResult(error="Incorrect password.")
        if account["role"] != expected_role:
            if expected_role == "admin":
                return AuthResult(error="Access denied. Administrator privileges required.")
            return AuthResult(error="Please use the Administrator Login.")
        public_account = {
            key: value for key, value in account.items()
            if key not in {"salt", "password_hash"}
        }
        return AuthResult(user=public_account)

    async def register_participant(
        self,
        name: str,
        email: str,
        password: str,
        staying_overnight: bool = False,
        accommodation: str = "",
        confirm_password: str = "",
    ) -> str | None:
        clean_name = (name or "").strip()
        normalized = (email or "").strip().lower()
        if not clean_name or not normalized or not password or not confirm_password:
            return "Please complete all fields."
        if len(clean_name) < 2 or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", normalized):
            return "Enter a valid full name and email address."
        if len(password) < 8:
            return "Password must be at least 8 characters."
        if password != confirm_password:
            return "The passwords do not match."
        if normalized in self._accounts:
            return "An account with this email already exists."

        self._accounts[normalized] = self._make_account(
            clean_name,
            normalized,
            password,
            "participant",
            staying_overnight=bool(staying_overnight),
            accommodation=(accommodation or "").strip(),
        )
        await self._persist()
        return None

    def account(self, email: str) -> dict | None:
        value = self._accounts.get((email or "").strip().lower())
        if value is None:
            return None
        public = {key: item for key, item in value.items() if key not in {"salt", "password_hash"}}
        return deepcopy(public)
