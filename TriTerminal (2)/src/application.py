"""TriTerminal's imperative controller and role-protected screen actions."""

import asyncio
import logging
import flet as ft
from app_state import AppState
from backend.event_queries import fetch_events
from backend.form_queries import fetch_form_summaries
from application_navigation import NavigationShell
from views.auth import auth_screen, welcome_screen
from views.dashboard import dashboard_screen
from views.events import announcement_detail_screen, announcements_screen, event_detail_screen, events_screen
from views.participants import confirm_delete, participant_dialog, participants_screen
from views.sections import attendance_screen, maps_screen, profile_screen, room_screen, settings_screen
from views.admin_workspace import (
    admin_dashboard, manage_announcements_screen, manage_attendance_screen,
    manage_activities_screen, manage_events_screen, manage_rooms_screen, reports_screen,
)
from views.forms import manage_forms_screen
from views.components import PAGE_BG

log = logging.getLogger("app.application")


class TriTerminalApp(NavigationShell):
    def __init__(self, page, auth_service):
        self.page = page
        # Development auth only; all admin CRUD in this prototype remains in-memory.
        # It is intentionally not wired to privileged Render API operations.
        self.data = AppState(auth_service)
        self._sync_room_availability()
        self.schedule_events = []
        self.schedule_status = "loading"
        self.schedule_error = None
        self.forms = []
        # There is no server-verified admin session yet. Never call GET /forms
        # with the development-only local login because the payload can contain PII.
        self.backend_admin_authorized = False
        self.forms_status = "blocked"
        self.forms_error = (
            "Live forms are paused until the backend verifies administrator permissions. "
            "No registration data has been loaded."
        )
        page.title = "TriTerminal"
        page.padding = 0
        page.bgcolor = PAGE_BG
        page.theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_900, use_material3=True)
        # Warm the read-only schedule query without blocking the Flet UI.
        asyncio.create_task(self._fetch_schedule_events())

    def notify(self, message, title="TriTerminal"):
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(title), content=ft.Text(message),
            actions=[ft.TextButton(content="Done", on_click=lambda: self.page.pop_dialog())],
        ))

    def set_auth_screen(self, screen):
        if screen in {"welcome", "participant_login", "admin_login", "register"}:
            self.data.screen = screen
            self.render()

    async def submit_auth(
        self, mode, name, email, password, staying_overnight=False,
        accommodation="", confirm_password="",
    ):
        if mode == "register":
            error = await self.data.register(
                name, email, password, staying_overnight, accommodation, confirm_password
            )
            if error:
                return error
            self.data.screen = "participant_login"
            self.render()
            self.notify("Your participant account is ready. Please sign in.", "Registration complete")
            return None
        role = "admin" if mode == "admin_login" else "participant"
        result = self.data.login(email, password, role)
        if result.error:
            log.info("Local development sign-in denied for requested role %s", role)
            return result.error
        log.info("Local development sign-in succeeded for role %s", result.user["role"])
        self.render()
        return None

    def navigate(self, screen):
        if screen == "logout":
            self.logout()
            return
        if not self.data.can_access(screen):
            admin_only = {
                "participants", "manage_events", "manage_forms", "manage_rooms", "manage_announcements",
                "manage_activities", "manage_attendance", "reports", "admin_settings", "admin_dashboard",
            }
            self.notify("Access denied. Administrator privileges required." if screen in admin_only
                        else "Please log in to continue.", "Access denied")
            self.data.screen = "admin_dashboard" if self.data.role == "admin" else "dashboard" if self.data.role else "welcome"
            self.render()
            return
        self.data.screen = screen
        self.data.event_detail = None
        self.data.announcement_detail = None
        self.render()

    async def retry_forms(self):
        """Retry only after a server-verified administrator session is available."""
        if not self.backend_admin_authorized:
            self.forms_status = "blocked"
            self.forms_error = (
                "Live forms cannot be loaded with local development login. "
                "Add server-verified administrator authorization before enabling this request."
            )
            self.render()
            return
        await self._fetch_forms()

    async def _fetch_forms(self):
        """Load safe summaries only after backend administrator authorization."""
        if not self.backend_admin_authorized:
            self.forms_status = "blocked"
            self.forms_error = (
                "Live forms are paused until the backend verifies administrator permissions. "
                "No registration data has been loaded."
            )
            return
        self.forms_status = "loading"
        self.forms_error = None
        self.render()
        try:
            self.forms = await fetch_form_summaries()
        except Exception:
            log.exception("Unable to load sanitized form summaries")
            self.forms_status = "error"
            self.forms_error = "Unable to load forms from the server. Please try again."
        else:
            self.forms_status = "ready"
            self.forms_error = None
        if self.data.screen == "manage_forms":
            self.render()

    async def retry_schedule_events(self):
        self.schedule_status = "loading"
        self.schedule_error = None
        self.render()
        await self._fetch_schedule_events()

    async def _fetch_schedule_events(self):
        try:
            self.schedule_events = await fetch_events()
        except Exception:
            log.exception("Unable to retrieve events from the Render API")
            self.schedule_status = "error"
            self.schedule_error = "Unable to load events from the server. Please try again."
        else:
            self.schedule_status = "ready"
            self.schedule_error = None
        if self.data.screen in {"events", "manage_events"}:
            self.render()

    def logout(self):
        self.data.logout()
        self.render()

    def _auth_view(self):
        mode = self.data.screen
        if mode == "welcome":
            content = welcome_screen(
                lambda: self.set_auth_screen("participant_login"),
                lambda: self.set_auth_screen("admin_login"),
                lambda: self.set_auth_screen("register"), self.page.width,
            )
        else:
            content = auth_screen(
                mode,
                lambda name, email, password, staying_overnight, accommodation, confirm_password:
                    self.submit_auth(
                        mode, name, email, password, staying_overnight,
                        accommodation, confirm_password,
                    ),
                self.set_auth_screen, self.page.width,
            )
        self.page.add(ft.SafeArea(expand=True, content=content))

    def _build_screen(self):
        screen = self.data.screen
        if not self.data.can_access(screen):
            self.data.screen = "admin_dashboard" if self.data.role == "admin" else "dashboard"
            screen = self.data.screen
        if screen == "dashboard":
            room = self.data.participant_room()
            return dashboard_screen(
                self.data.events, self.data.announcements, self.navigate,
                len(self.data.participants), self.data.profile["name"],
                room["room"] if room else "Unassigned",
                self.data.attendance.get(self.data.profile["email"].lower(), False),
            )
        if screen == "events":
            return events_screen(
                self.schedule_events,
                self.open_event,
                status=self.schedule_status,
                error=self.schedule_error,
                on_retry=self.retry_schedule_events,
            )
        if screen == "event_detail" and self.data.event_detail:
            return event_detail_screen(self.data.event_detail, lambda: self.navigate("events"))
        if screen == "room":
            return room_screen(self.data.participant_room())
        if screen == "attendance":
            key = self.data.profile["email"].lower()
            return attendance_screen(self.data.attendance.get(key, False), self.toggle_attendance)
        if screen == "announcements":
            return announcements_screen(self.data.announcements, self.open_announcement)
        if screen == "announcement_detail" and self.data.announcement_detail:
            return announcement_detail_screen(self.data.announcement_detail, lambda: self.navigate("announcements"))
        if screen == "maps":
            return maps_screen()
        if screen == "profile":
            profile = self.data.profile
            record = next((p for p in self.data.participants if p["email"].lower() == profile["email"].lower()), None)
            registered = [record["event"]] if record and record["event"] != "Not assigned" else []
            return profile_screen(profile, registered, self.edit_profile,
                                  lambda: self.navigate("settings"), self.logout)
        if screen == "settings":
            return settings_screen(self.data.profile, lambda: None, lambda: self.navigate("profile"))
        if screen == "admin_dashboard":
            return admin_dashboard(self.data.events, self.data.participants, self.data.rooms,
                                   self.data.announcements, self.data.attendance, self.navigate)
        if screen == "participants":
            names = [event["name"] for event in self.data.events]
            return participants_screen(
                self.data.participants, names,
                lambda event_names: participant_dialog(self.page, event_names, self.save_participant,
                    participants=self.data.participants, rooms=self.data.rooms),
                lambda participant: participant_dialog(self.page, names, self.save_participant,
                    participant, self.data.participants, self.data.rooms),
                lambda participant: confirm_delete(self.page, participant, self.delete_participant),
                self.page.width,
            )
        if screen == "manage_events":
            return manage_events_screen(
                self.schedule_events,
                status=self.schedule_status,
                error=self.schedule_error,
                on_retry=self.retry_schedule_events,
            )
        if screen == "manage_forms":
            return manage_forms_screen(
                self.forms,
                status=self.forms_status,
                error=self.forms_error,
                on_retry=self.retry_forms,
            )
        if screen == "manage_rooms":
            return manage_rooms_screen(self.data.rooms, self.page,
                lambda record: self.save_record("rooms", record), lambda record: self.delete_record("rooms", record))
        if screen == "manage_activities":
            return manage_activities_screen(self.data.activities, self.page,
                lambda record: self.save_record("activities", record), lambda record: self.delete_record("activities", record))
        if screen == "manage_announcements":
            return manage_announcements_screen(self.data.announcements, self.page,
                lambda record: self.save_record("announcements", record), lambda record: self.delete_record("announcements", record))
        if screen == "manage_attendance":
            return manage_attendance_screen(self.data.participants, self.data.attendance, self.toggle_participant_attendance)
        if screen == "reports":
            return reports_screen(self.data.participants, self.data.events, self.data.rooms,
                                  self.data.announcements, self.data.attendance)
        if screen == "admin_settings":
            return settings_screen(self.data.profile, lambda: None, lambda: self.navigate("admin_dashboard"))
        return ft.Text("Screen unavailable")

    def open_event(self, event):
        self.data.event_detail = event
        self.data.screen = "event_detail"
        self.render()

    def open_announcement(self, announcement):
        self.data.announcement_detail = announcement
        self.data.screen = "announcement_detail"
        self.render()

    def toggle_attendance(self):
        key = self.data.profile["email"].lower()
        self.data.attendance[key] = not self.data.attendance.get(key, False)
        self.notify("You are now checked in." if self.data.attendance[key] else "You have checked out successfully.")
        self.render()

    def toggle_participant_attendance(self, participant):
        key = participant["email"].lower()
        self.data.attendance[key] = not self.data.attendance.get(key, False)
        self.notify(
            f'{participant["name"]} checked in locally.' if self.data.attendance[key]
            else f'{participant["name"]} checked out locally.',
            "Attendance updated",
        )
        self.render()

    def save_participant(self, participant):
        room_number = participant.get("room", "Unassigned")
        if room_number and room_number != "Unassigned":
            room = next((item for item in self.data.rooms if item["room"] == room_number), None)
            if room is None:
                self.notify("Select a room from the local room list.", "Room unavailable")
                return False
            occupants = sum(
                person["room"] == room_number and person["id"] != participant.get("id")
                for person in self.data.participants
            )
            if occupants >= int(room.get("capacity", 0)):
                self.notify(f"{room_number} is at capacity. Choose another room.", "Room full")
                return False
        self.data.save_participant(participant)
        self._sync_room_availability()
        self.render()
        return True

    def delete_participant(self, participant):
        self.data.delete_participant(participant)
        self._sync_room_availability()
        self.render()

    def save_record(self, collection, record):
        if collection == "rooms":
            existing = next((room for room in self.data.rooms if room.get("id") == record.get("id")), None)
            if existing and existing["room"] != record["room"] and any(
                person["room"] == existing["room"] for person in self.data.participants
            ):
                self.notify("This room is assigned to participants. Reassign them before renaming it.", "Room is assigned")
                return False
            occupied = sum(person["room"] == record["room"] for person in self.data.participants)
            if int(record.get("capacity", 0)) < occupied:
                self.notify(f"Capacity cannot be less than the {occupied} current occupant(s).", "Invalid capacity")
                return False
            record["available"] = occupied < int(record["capacity"])
        self.data.save_record(collection, record)
        if collection == "rooms":
            self._sync_room_availability()
        self.render()
        return True

    def delete_record(self, collection, record):
        if collection == "rooms":
            for participant in self.data.participants:
                if participant["room"] == record["room"]:
                    participant["room"] = "Unassigned"
        self.data.delete_record(collection, record)
        self._sync_room_availability()
        self.render()

    def _sync_room_availability(self):
        """Derive local room availability from local occupancy and capacity."""
        for room in self.data.rooms:
            count = sum(person["room"] == room["room"] for person in self.data.participants)
            room["available"] = count < int(room.get("capacity", 0))

    def edit_profile(self):
        name = ft.TextField(label="Full name", value=self.data.profile["name"], prefix_icon=ft.Icons.PERSON_OUTLINE)
        email = ft.TextField(label="Email", value=self.data.profile["email"], prefix_icon=ft.Icons.EMAIL_OUTLINED)
        error = ft.Text("", color=ft.Colors.RED_700, size=13)
        def save():
            if len((name.value or "").strip()) < 2 or "@" not in (email.value or ""):
                error.value = "Enter a name and valid email address."
                error.update()
                return
            self.data.profile["name"] = name.value.strip()
            self.data.profile["email"] = email.value.strip()
            if self.data.current_user:
                self.data.current_user.update(name=name.value.strip(), email=email.value.strip())
            self.page.pop_dialog()
            self.render()
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Edit profile"),
            content=ft.Column(tight=True, spacing=12, controls=[name, email, error]),
            actions=[ft.TextButton(content="Cancel", on_click=lambda: self.page.pop_dialog()),
                     ft.Button(content="Save", on_click=save)],
        ))


def main(page: ft.Page, auth_service):
    TriTerminalApp(page, auth_service).render()
