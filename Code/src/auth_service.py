"""Backend-backed account authentication and local registration cache."""

from copy import deepcopy
from dataclasses import dataclass
import hashlib
import hmac
import json
import logging
import re
import secrets

import httpx2 as httpx
from backend import API_BASE_URL
from backend.http_client import request_json
from backend.user import User
from cryptography.fernet import InvalidToken


LOCAL_ACCOUNTS_KEY = "triterminal.dev_auth.accounts.v1"
logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AuthResult:
    user: dict | None = None
    error: str | None = None


class LocalAuthService:
    """Validate backend accounts and cache local registration details."""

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

        if raw is None:
            await self._persist()

    async def _persist(self):
        await self._preferences.set(LOCAL_ACCOUNTS_KEY, json.dumps(self._accounts))

    async def login(self, email: str, password: str, expected_role: str) -> AuthResult:
        normalized = (email or "").strip().lower()
        if not normalized or not password:
            return AuthResult(error="Please complete all fields.")

        try:
            records = await request_json("GET", f"{API_BASE_URL.rstrip('/')}/users")
        except httpx.HTTPError as err:
            logger.error("Backend sign-in request failed: %s", err)
            return AuthResult(error="Could not connect to the account service. Please try again.")
        except ValueError as err:
            logger.error("Backend returned invalid JSON during sign-in: %s", err)
            return AuthResult(error="The account service returned an invalid response.")

        if not isinstance(records, list):
            logger.error("Backend returned an invalid user list during sign-in.")
            return AuthResult(error="The account service returned an invalid response.")

        account = next(
            (
                record for record in records
                if isinstance(record, dict)
                and str(record.get("email") or "").strip().lower() == normalized
            ),
            None,
        )
        if account is None:
            return AuthResult(error="Account not found. Please register first.")

        stored_password = account.get("password")
        if not isinstance(stored_password, str) or not stored_password:
            return AuthResult(error="This account does not have a usable password.")
        if stored_password.startswith("gAAAA"):
            try:
                stored_password = User.decode(stored_password)
            except (InvalidToken, RuntimeError, ValueError, UnicodeError):
                logger.exception("Could not decrypt a backend user password.")
                return AuthResult(error="Could not verify this account. Check the encryption key.")

        if not hmac.compare_digest(stored_password, password):
            return AuthResult(error="Incorrect password.")

        raw_role = str(account.get("role") or account.get("type") or "").strip().casefold()
        roles = {
            "admin": "admin",
            "administrator": "admin",
            "participant": "participant",
        }
        account_role = roles.get(raw_role)
        if account_role is None:
            return AuthResult(error="This account does not have a supported role.")
        if account_role != expected_role:
            if expected_role == "admin":
                return AuthResult(error="Access denied. Administrator privileges required.")
            return AuthResult(error="Please use the Administrator Login.")

        public_account = {
            "id_pk": account.get("id_pk"),
            "username": account.get("username"),
            "name": account.get("name") or account.get("username") or normalized,
            "email": account.get("email"),
            "phone": account.get("phone"),
            "role": account_role,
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

        try:
            records = await request_json("GET", f"{API_BASE_URL.rstrip('/')}/users")
        except httpx.HTTPError as err:
            logger.error("Backend registration lookup failed: %s", err)
            return "Could not connect to the account service. Please try again."
        except ValueError as err:
            logger.error("Backend returned invalid JSON during registration lookup: %s", err)
            return "The account service returned an invalid response."

        if not isinstance(records, list):
            return "The account service returned an invalid response."
        if any(
            isinstance(record, dict)
            and str(record.get("email") or "").strip().lower() == normalized
            for record in records
        ):
            return "An account with this email already exists."

        try:
            encrypted_password = User.encode(password)
        except (RuntimeError, ValueError) as err:
            logger.error("Could not encrypt a new account password: %s", err)
            return "Password encryption is not configured. Contact the administrator."

        try:
            await request_json(
                "POST",
                f"{API_BASE_URL.rstrip('/')}/users",
                json={
                    "username": normalized.split("@", 1)[0],
                    "name": clean_name,
                    "email": normalized,
                    "password": encrypted_password,
                    "type": "Participant",
                    "phone": None,
                    "role": "Participant",
                },
            )
        except httpx.HTTPError as err:
            logger.error("Backend registration request failed: %s", err)
            return "Could not connect to the account service. Please try again."
        except ValueError as err:
            logger.error("Backend returned invalid JSON after registration: %s", err)
            return "The account service returned an invalid response."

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
