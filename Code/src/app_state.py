"""In-memory session and domain state, isolated from the Flet view layer."""

from copy import deepcopy

from auth_service import LocalAuthService
from data import ANNOUNCEMENTS, EVENTS, INITIAL_ACTIVITIES, INITIAL_ROOMS, initial_participants

PARTICIPANT_SCREENS = {
    "dashboard", "events", "event_detail", "room", "attendance",
    "announcements", "announcement_detail", "maps", "profile", "settings",
}
ADMIN_SCREENS = {
    "admin_dashboard", "event_dashboard", "participants", "manage_events", "manage_forms", "manage_areas",
    "manage_rooms", "manage_activities", "manage_announcements", "manage_attendance", "reports", "admin_settings",
}
EVENT_SCOPED_ADMIN_SCREENS = {
    "event_dashboard", "participants", "manage_forms", "manage_areas", "manage_rooms",
    "manage_activities", "manage_attendance", "reports",
}


class AppState:
    """Session-only state for the prototype; replace service adapters for production."""

    def __init__(self, auth_service):
        self.auth = auth_service
        self.current_user = None
        self.screen = "welcome"
        self.events = deepcopy(EVENTS)
        self.announcements = deepcopy(ANNOUNCEMENTS)
        self.rooms = deepcopy(INITIAL_ROOMS)
        self.areas = []
        self.activities = deepcopy(INITIAL_ACTIVITIES)
        self.participants = initial_participants()
        self.attendance = {p["email"].lower(): False for p in self.participants}
        self.profile = {"name": "", "email": "", "dietary": "None", "phone": ""}
        self.event_detail = None
        self.selected_event = None
        self.announcement_detail = None

    @property
    def role(self):
        return self.current_user.get("role") if self.current_user else None

    def can_access(self, screen):
        if self.role == "admin":
            if screen in EVENT_SCOPED_ADMIN_SCREENS and self.selected_event is None:
                return False
            return screen in ADMIN_SCREENS
        if self.role == "participant":
            return screen in PARTICIPANT_SCREENS
        return False

    async def login(self, email, password, expected_role):
        result = await self.auth.login(email, password, expected_role)
        if result.user:
            self.current_user = result.user
            self.profile.update(name=result.user["name"], email=result.user["email"])
            self.screen = "admin_dashboard" if self.role == "admin" else "dashboard"
            self.attendance.setdefault(self.profile["email"].lower(), False)
        return result

    async def register(
        self, name, email, password, staying_overnight=False,
        accommodation="", confirm_password="",
    ):
        error = await self.auth.register_participant(
            name, email, password, staying_overnight, accommodation, confirm_password
        )
        if error:
            return error
        user = self.auth.account(email)
        if user is None:
            return "Registration could not be loaded. Please try again."
        self.participants.append({
            "id": max((p["id"] for p in self.participants), default=0) + 1,
            "name": user["name"], "email": user["email"],
            "event": "Not assigned", "room": "Unassigned",
            "staying_overnight": bool(staying_overnight),
            "accommodation": (accommodation or "").strip(),
        })
        self.attendance[user["email"].lower()] = False
        return None

    def logout(self):
        self.current_user = None
        self.profile.update(name="", email="", dietary="None", phone="")
        self.event_detail = None
        self.selected_event = None
        self.announcement_detail = None
        self.screen = "welcome"

    @staticmethod
    def _next_id(items, field="id"):
        numbers = []
        for item in items:
            value = item.get(field)
            if isinstance(value, int):
                numbers.append(value)
            elif isinstance(value, str) and "-" in value:
                try:
                    numbers.append(int(value.rsplit("-", 1)[1]))
                except ValueError:
                    pass
        return max(numbers, default=0) + 1

    def save_participant(self, participant):
        saved = dict(participant)
        if saved.get("id") is None:
            saved["id"] = self._next_id(self.participants)
            self.participants.append(saved)
            self.attendance.setdefault(saved["email"].lower(), False)
        else:
            for index, row in enumerate(self.participants):
                if row["id"] == saved["id"]:
                    old_email = row["email"].lower()
                    self.participants[index] = saved
                    self.attendance.setdefault(saved["email"].lower(), self.attendance.get(old_email, False))
                    break

    def delete_participant(self, participant):
        self.participants = [p for p in self.participants if p["id"] != participant["id"]]
        self.attendance.pop(participant["email"].lower(), None)

    def save_record(self, collection, record):
        rows = getattr(self, collection)
        saved = dict(record)
        if not saved.get("id"):
            saved["id"] = f"{collection}-{self._next_id(rows)}"
            rows.append(saved)
        else:
            for index, row in enumerate(rows):
                if row.get("id") == saved["id"]:
                    rows[index] = saved
                    break

    def delete_record(self, collection, record):
        rows = getattr(self, collection)
        setattr(self, collection, [row for row in rows if row.get("id") != record.get("id")])

    def participant_room(self):
        email = self.profile.get("email", "").lower()
        participant = next((p for p in self.participants if p["email"].lower() == email), None)
        room_number = participant.get("room", "Unassigned") if participant else "Unassigned"
        return next((room for room in self.rooms if room["room"] == room_number), None)
