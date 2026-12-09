"""TriTerminal's imperative controller and role-protected screen actions."""

import asyncio
import datetime
import logging
import flet as ft
import httpx2 as httpx
import requests
from app_state import AppState
from backend.event_queries import create_event as create_backend_event, fetch_events
from backend.form_queries import fetch_form_summaries
from backend.forms import Forms
from backend.room import Room
from backend import API_BASE_URL
from backend.http_client import request_json, response_detail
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
from views.event_dashboard import event_dashboard
from views.components import PAGE_BG

log = logging.getLogger("app.application")


class TriTerminalApp(NavigationShell):
    def __init__(self, page, auth_service):
        self.page = page
        # Account identity comes from the backend; privileged CRUD remains disabled
        # until the backend provides server-verified authorization.
        self.data = AppState(auth_service)
        self._sync_room_availability()
        self.schedule_events = []
        self.schedule_status = "loading"
        self.schedule_error = None
        self.forms = []
        self.local_form_drafts = []
        self.forms_service_email = None
        self.forms_email_status = "idle"
        self.forms_email_error = None
        # There is no server-verified admin session yet. Never load form PII or
        # write forms/participants through Render using local development auth.
        self.backend_admin_authorized = False
        self.forms_status = "blocked"
        self.forms_error = (
            "Live forms are paused until the backend verifies administrator permissions. "
            "No registration data has been loaded."
        )
        self.backend_rooms = []
        self.rooms_status = "idle"
        self.rooms_error = None
        page.title = "TriTerminal"
        page.padding = 0
        page.bgcolor = PAGE_BG
        page.theme = ft.Theme(color_scheme_seed=ft.Colors.BLUE_900, use_material3=True)

    def notify(self, message, title="TriTerminal"):
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text(title), content=ft.Text(message),
            actions=[ft.TextButton(content="Done", on_click=lambda: self.page.pop_dialog())],
        ))

    def set_auth_screen(self, screen):
        if screen in {"welcome", "admin_login", "participant_login", "register"}:
            self.data.screen = screen
            self.render()

    async def submit_auth(
        self, mode, name, email, password, staying_overnight=False,
        accommodation="", confirm_password="",
    ):
        if mode == "register":
            error = await self.data.register(
                name, email, password, staying_overnight, accommodation, confirm_password,
            )
            if error:
                return error
            self.data.screen = "participant_login"
            self.render()
            return None

        expected_role = {"admin_login": "admin", "participant_login": "participant"}.get(mode)
        if expected_role is None:
            return "Please choose a valid sign-in option."
        result = await self.data.login(email, password, expected_role)
        if result.error:
            log.info("Sign-in denied for requested role %s", expected_role)
            return result.error
        if result.user.get("id_pk") is None:
            self.data.logout()
            return "This account is missing its backend user ID."
        log.info("Sign-in succeeded for role %s", result.user["role"])
        await self._fetch_schedule_events()
        self.render()
        return None

    def navigate(self, screen):
        if screen == "logout":
            self.logout()
            return
        if not self.data.can_access(screen):
            if self.data.role == "admin" and screen in {
                "event_dashboard", "participants", "manage_forms", "manage_rooms",
                "manage_activities", "manage_attendance", "reports",
            } and self.data.selected_event is None:
                message = "Select an event before opening event-specific information."
            else:
                message = "Access denied. Administrator privileges required."
            self.notify(message, "Access denied")
            self.data.screen = "admin_dashboard" if self.data.role == "admin" else "dashboard"
            self.render()
            return
        if screen in {"admin_dashboard", "manage_events", "manage_announcements", "admin_settings"}:
            self.data.selected_event = None
        self.data.screen = screen
        self.data.event_detail = None
        self.data.announcement_detail = None
        if screen == "manage_rooms" and self.rooms_status in {"idle", "error"}:
            asyncio.create_task(self._fetch_backend_rooms())
        if screen == "manage_forms" and self.forms_email_status in {"idle", "error"}:
            self.forms_email_status = "loading"
            self.forms_email_error = None
            asyncio.create_task(self._fetch_forms_service_email())
        self.render()

    async def _fetch_forms_service_email(self):
        """Use the provided read-only Forms helper to request its app email."""
        event = self.data.selected_event
        if event is None:
            self.forms_email_status = "error"
            self.forms_email_error = "Select an event before viewing form setup."
            return
        try:
            form_client = Forms(user_fk=None, drive_url="", data={}, event_fk=event.get("id"))
            self.forms_service_email = form_client.get_app_email()
            if not self.forms_service_email:
                raise ValueError("The forms app-email endpoint did not return an email.")
        except Exception:
            log.exception("Unable to retrieve the Google service account email")
            self.forms_service_email = None
            self.forms_email_status = "error"
            self.forms_email_error = "The service account email could not be retrieved. Check the Forms API endpoint and connection."
        else:
            self.forms_email_status = "ready"
            self.forms_email_error = None
        if self.data.screen == "manage_forms":
            self.render()

    async def retry_forms_service_email(self):
        self.forms_email_status = "loading"
        self.forms_email_error = None
        self.render()
        await self._fetch_forms_service_email()

    def save_local_form_draft(self, sheet_url, mapping):
        """Save only a session-local setup draft; never send POST /forms."""
        event = self.data.selected_event
        if event is None:
            self.notify("Select an event before creating a form draft.", "Event required")
            return False
        form = Forms(
            user_fk=None,
            drive_url=sheet_url,
            data=mapping,
            event_fk=event.get("id"),
        )
        payload = form.to_json()
        local_id = f"LOCAL-{len(self.local_form_drafts) + 1:03d}"
        payload.update({
            "local_id": local_id,
            "status": "Local draft · not sent",
            "mapping_summary": " · ".join(f"{key.title()}: {value}" for key, value in mapping.items()),
        })
        self.local_form_drafts.append(payload)
        self.notify("Form setup saved as a local draft only. Nothing was sent to Render.", "Draft saved")
        self.render()
        return True

    @staticmethod
    def _normalize_backend_room(record):
        """Map the backend room schema into the room screen's presentation fields."""
        record = dict(record)
        room_id = record.get("id_pk", record.get("id"))
        room_number = record.get("room") or record.get("room_number") or record.get("type") or "Unnamed room"
        building = record.get("building") or record.get("description") or "Building not specified"
        try:
            capacity = int(record.get("capacity", 2))
        except (TypeError, ValueError):
            capacity = 2
        available = record.get("available")
        if not isinstance(available, bool):
            available = True
        return {
            "id": room_id,
            "room": str(room_number),
            "building": str(building),
            "capacity": capacity,
            "available": available,
            "area_fk": record.get("area_fk"),
            "event_fk": record.get("event_fk"),
        }

    async def _fetch_backend_rooms(self):
        self.rooms_status = "loading"
        self.rooms_error = None
        self.render()
        try:
            records = await request_json("GET", f"{API_BASE_URL.rstrip('/')}/rooms")
            if not isinstance(records, list):
                raise ValueError("The rooms endpoint did not return a list.")
            self.backend_rooms = [
                self._normalize_backend_room(record)
                for record in records
                if isinstance(record, dict)
            ]
            self.rooms_status = "ready"
            self.rooms_error = None
        except (httpx.HTTPError, ValueError) as error:
            log.exception("Unable to load rooms from the backend")
            self.backend_rooms = []
            self.rooms_status = "error"
            self.rooms_error = f"Unable to load rooms from the backend: {error}"
        if self.data.screen == "manage_rooms":
            self.render()

    async def retry_backend_rooms(self):
        await self._fetch_backend_rooms()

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
        user = self.data.current_user
        user_fk = user.get("id_pk") if user else None
        if user_fk is None:
            self.schedule_events = []
            self.schedule_status = "ready"
            self.schedule_error = None
            return

        try:
            self.schedule_events = await fetch_events(user_fk)
        except Exception:
            log.exception("Unable to retrieve events from the Render API")
            self.schedule_status = "error"
            self.schedule_error = "Unable to load events from the server. Please try again."
        else:
            self.schedule_status = "ready"
            self.schedule_error = None
        if self.data.screen in {"events", "manage_events", "admin_dashboard"}:
            self.render()

    async def create_event(self, name, start_time, end_time, location):
        """Create an event owned by the signed-in user and refresh their event list."""
        user = self.data.current_user
        if user is None:
            return "Sign in before creating an event."
        if self.data.role != "admin":
            return "Only administrators can create events."
        raw_user_fk = user.get("id_pk")
        if isinstance(raw_user_fk, bool):
            return "Your account is missing a valid backend user ID."
        try:
            user_fk = int(raw_user_fk)
        except (TypeError, ValueError):
            return "Your account is missing a valid backend user ID."
        if user_fk <= 0:
            return "Your account is missing a valid backend user ID."
        if not isinstance(name, str) or not name.strip():
            return "Event name is required."
        clean_location = location.strip() if isinstance(location, str) else ""

        try:
            start = self._parse_event_datetime(start_time, "Start date and time")
            end = (
                self._parse_event_datetime(end_time, "End date and time")
                if isinstance(end_time, str) and end_time.strip()
                else None
            )
            if end is not None and end <= start:
                return "End date and time must be after the start."

            await create_backend_event(
                user_fk=user_fk,
                name=name.strip(),
                start_time=self._format_event_timestamp(start),
                end_time=self._format_event_timestamp(end) if end else None,
                created_date=self._format_event_timestamp(
                    datetime.datetime.now(datetime.timezone.utc)
                ),
                location=clean_location or None,
            )
        except httpx.HTTPError as error:
            response = getattr(error, "response", None)
            if response is None:
                log.error("Unable to create event: %s", response_detail(error))
                return "The event could not be saved. Check the backend connection and try again."

            status_code = response.status_code
            log.error(
                "Unable to create event (HTTP %s): %s",
                status_code,
                response_detail(error),
            )
            if status_code < 500:
                return (
                    f"The backend rejected the event (HTTP {status_code}). "
                    "Check the app log for details."
                )
            return (
                f"The backend could not save the event (HTTP {status_code}). "
                "Check the app log for details."
            )
        except (TypeError, ValueError, RuntimeError) as error:
            log.error("Invalid event data or backend response: %s", error)
            return str(error)

        try:
            self.schedule_events = await fetch_events(user_fk)
        except (httpx.HTTPError, ValueError) as error:
            log.error("Event created, but the user's event list could not refresh: %s", error)
            self.schedule_status = "error"
            self.schedule_error = (
                "The event was created, but the event list could not refresh. "
                "Retry loading before creating it again."
            )
            return None

        self.schedule_status = "ready"
        self.schedule_error = None
        return None

    @staticmethod
    def _parse_event_datetime(value, field_name):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{field_name} is required.")
        try:
            parsed = datetime.datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError(f"{field_name} must use ISO 8601 format.") from error
        if parsed.tzinfo is None:
            parsed = parsed.astimezone()
        return parsed.astimezone(datetime.timezone.utc)

    @staticmethod
    def _format_event_timestamp(value):
        """Format UTC values without an offset for PostgreSQL timestamp columns."""
        return (
            value.astimezone(datetime.timezone.utc)
            .replace(tzinfo=None)
            .isoformat()
        )

    def logout(self):
        self.data.logout()
        self.schedule_events = []
        self.schedule_status = "loading"
        self.schedule_error = None
        self.render()

    def _auth_view(self):
        mode = self.data.screen
        if mode == "welcome":
            content = welcome_screen(
                lambda: self.set_auth_screen("admin_login"),
                lambda: self.set_auth_screen("participant_login"),
                lambda: self.set_auth_screen("register"),
                self.page.width,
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

    def _event_records(self, collection):
        """Return only records whose event foreign key matches the selected event ID."""
        event = self.data.selected_event
        if event is None:
            return []
        event_id = event.get("id")
        return [
            row for row in getattr(self.data, collection)
            if row.get("event_id", row.get("event_fk")) is not None
            and str(row.get("event_id", row.get("event_fk"))) == str(event_id)
        ]

    def _build_screen(self):
        screen = self.data.screen
        if not self.data.can_access(screen):
            self.data.screen = "admin_dashboard" if self.data.role == "admin" else "dashboard"
            screen = self.data.screen
        if screen == "dashboard":
            room = self.data.participant_room()
            return dashboard_screen(
                self.schedule_events, self.data.announcements, self.navigate,
                0, self.data.profile["name"],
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
            registered = [event["name"] for event in self.schedule_events]
            return profile_screen(profile, registered, self.edit_profile,
                                  lambda: self.navigate("settings"), self.logout)
        if screen == "settings":
            return settings_screen(self.data.profile, lambda: None, lambda: self.navigate("profile"))
        if screen == "admin_dashboard":
            def announcement_date(item):
                raw_date = str(item.get("date") or "")
                for date_format in ("%B %d, %Y", "%Y-%m-%d", "%m/%d/%Y"):
                    try:
                        return datetime.datetime.strptime(raw_date, date_format)
                    except ValueError:
                        continue
                return datetime.datetime.min

            announcements = sorted(
                self.data.announcements,
                key=announcement_date,
                reverse=True,
            )
            return admin_dashboard(
                self.schedule_events, announcements, self.open_event,
                status=self.schedule_status, error=self.schedule_error,
                on_retry=self.retry_schedule_events,
            )
        if screen == "event_dashboard" and self.data.selected_event:
            return event_dashboard(self.data.selected_event, self.navigate,
                                   lambda: self.navigate("admin_dashboard"))
        if screen == "participants":
            scoped_participants = self._event_records("participants")
            names = [self.data.selected_event["name"]] if self.data.selected_event else []
            return participants_screen(
                scoped_participants, names,
                lambda event_names: participant_dialog(self.page, event_names, self.save_participant,
                    participants=scoped_participants, rooms=self._event_records("rooms")),
                lambda participant: participant_dialog(self.page, names, self.save_participant,
                    participant, scoped_participants, self._event_records("rooms")),
                lambda participant: confirm_delete(self.page, participant, self.delete_participant),
                self.page.width,
            )
        if screen == "manage_events":
            return manage_events_screen(
                self.schedule_events,
                status=self.schedule_status,
                error=self.schedule_error,
                on_retry=self.retry_schedule_events,
                on_open_event=self.open_event,
                page=self.page,
                on_create_event=self.create_event,
                on_event_created=self.render,
            )
        if screen == "manage_forms" and self.data.selected_event:
            event_id = self.data.selected_event.get("id")
            scoped_forms = [form for form in self.forms if str(form.get("event_fk")) == str(event_id)]
            local_drafts = [draft for draft in self.local_form_drafts
                            if str(draft.get("event_fk")) == str(event_id)]
            return manage_forms_screen(
                self.page, self.data.selected_event, scoped_forms, local_drafts,
                status=self.forms_status, error=self.forms_error, on_retry=self.retry_forms,
                service_email=self.forms_service_email, email_status=self.forms_email_status,
                email_error=self.forms_email_error, on_retry_email=self.retry_forms_service_email,
                on_create=self.save_local_form_draft,
            )
        if screen == "manage_rooms":
            return manage_rooms_screen(
                self.backend_rooms,
                self.page,
                lambda record: self.save_record("rooms", record),
                lambda record: self.delete_record("rooms", record),
                status=self.rooms_status,
                error=self.rooms_error,
                on_retry=self.retry_backend_rooms,
            )
        if screen == "manage_activities":
            scoped_activities = self._event_records("activities")
            selected_name = self.data.selected_event.get("name") if self.data.selected_event else None
            return manage_activities_screen(scoped_activities, self.page,
                lambda record: self.save_record("activities", record),
                lambda record: self.delete_record("activities", record), selected_name)
        if screen == "manage_announcements":
            return manage_announcements_screen(self.data.announcements, self.page,
                lambda record: self.save_record("announcements", record), lambda record: self.delete_record("announcements", record))
        if screen == "manage_attendance":
            scoped_participants = self._event_records("participants")
            event_id = self.data.selected_event.get("id")
            scoped_attendance = {
                str(person.get("email") or "").lower(): self.data.attendance.get(
                    self._event_attendance_key(person, event_id), False
                )
                for person in scoped_participants
            }
            return manage_attendance_screen(
                scoped_participants, scoped_attendance,
                self.toggle_participant_attendance, self.data.selected_event,
            )
        if screen == "reports" and self.data.selected_event:
            scoped_participants = self._event_records("participants")
            scoped_rooms = self._event_records("rooms")
            scoped_announcements = self._event_records("announcements")
            event_id = self.data.selected_event.get("id")
            scoped_attendance = {
                str(person.get("email") or "").lower(): self.data.attendance.get(
                    self._event_attendance_key(person, event_id), False
                )
                for person in scoped_participants
            }
            return reports_screen(
                scoped_participants, [self.data.selected_event], scoped_rooms,
                scoped_announcements, scoped_attendance, self.data.selected_event,
            )
        if screen == "admin_settings":
            return settings_screen(self.data.profile, lambda: None, lambda: self.navigate("admin_dashboard"))
        return ft.Text("Screen unavailable")

    def open_event(self, event):
        if not isinstance(event, dict) or event.get("id") is None:
            self.notify("This event has no backend ID and cannot be opened safely.", "Event unavailable")
            return
        self.data.selected_event = dict(event)
        self.data.event_detail = None
        self.data.screen = "event_dashboard"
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

    @staticmethod
    def _event_attendance_key(participant, event_id):
        return f"{event_id}:{str(participant.get('email') or '').lower()}"

    def toggle_participant_attendance(self, participant):
        event_id = (self.data.selected_event or {}).get("id")
        key = self._event_attendance_key(participant, event_id)
        self.data.attendance[key] = not self.data.attendance.get(key, False)
        self.notify(
            f'{participant["name"]} checked in locally.' if self.data.attendance[key]
            else f'{participant["name"]} checked out locally.',
            "Attendance updated",
        )
        self.render()

    def save_participant(self, participant):
        if self.data.selected_event is None:
            self.notify("Select an event before changing its participant list.", "Event required")
            return False
        participant = dict(participant)
        participant["event"] = self.data.selected_event.get("name")
        participant["event_id"] = self.data.selected_event.get("id")
        room_number = participant.get("room", "Unassigned")
        if room_number and room_number != "Unassigned":
            room = next((item for item in self._event_records("rooms") if item["room"] == room_number), None)
            if room is None:
                self.notify("Select a room assigned to this event from the local room list.", "Room unavailable")
                return False
            occupants = sum(
                person.get("room") == room_number and person.get("id") != participant.get("id")
                for person in self._event_records("participants")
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
        record = dict(record)
        if collection == "rooms":
            if self.data.selected_event is None:
                self.notify("Select an event before editing room data.", "Event required")
                return False
            try:
                capacity = int(record.get("capacity", 0))
                if capacity < 1:
                    raise ValueError
            except (TypeError, ValueError):
                self.notify("Capacity must be a positive whole number.", "Invalid capacity")
                return False

            existing = next(
                (room for room in self.backend_rooms if str(room.get("id")) == str(record.get("id"))),
                None,
            )
            try:
                room = Room(
                    area_fk=existing.get("area_fk") if existing and existing.get("area_fk") is not None
                    else self.data.selected_event.get("id"),
                    room_type=str(record["room"]).strip(),
                    description=str(record["building"]).strip(),
                    id_pk=record.get("id"),
                )
                room.save()
            except (requests.exceptions.RequestException, ValueError, RuntimeError) as error:
                log.exception("Unable to save room to the backend")
                self.notify(f"The room could not be saved to the backend: {error}", "Backend error")
                return False

            saved = self._normalize_backend_room({
                "id_pk": room.id_pk,
                "type": room.type,
                "description": room.description,
                "area_fk": room.area_fk,
                "capacity": capacity,
                "available": True,
            })
            if existing:
                index = next(
                    (i for i, item in enumerate(self.backend_rooms)
                     if str(item.get("id")) == str(record.get("id"))),
                    None,
                )
                if index is not None:
                    self.backend_rooms[index] = saved
            else:
                self.backend_rooms.append(saved)
            asyncio.create_task(self._fetch_backend_rooms())
            self.render()
            return True

        if collection in {"rooms", "activities"}:
            if self.data.selected_event is None:
                self.notify("Select an event before editing event-specific data.", "Event required")
                return False
            record["event_id"] = self.data.selected_event.get("id")
            if collection == "activities":
                record["event"] = self.data.selected_event.get("name")
        if collection == "rooms":
            existing = next((room for room in self.data.rooms if room.get("id") == record.get("id")), None)
            scoped_participants = self._event_records("participants")
            if existing and existing["room"] != record["room"] and any(
                person.get("room") == existing["room"] for person in scoped_participants
            ):
                self.notify("This room is assigned to participants. Reassign them before renaming it.", "Room is assigned")
                return False
            occupied = sum(person.get("room") == record["room"] for person in scoped_participants)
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
            try:
                room = Room(
                    area_fk=record.get("area_fk") or self.data.selected_event.get("id"),
                    room_type=str(record["room"]).strip(),
                    description=str(record["building"]).strip(),
                    id_pk=record.get("id"),
                )
                room.delete()
            except (requests.exceptions.RequestException, ValueError, RuntimeError) as error:
                log.exception("Unable to delete room from the backend")
                self.notify(f"The room could not be deleted from the backend: {error}", "Backend error")
                return
            self.backend_rooms = [
                item for item in self.backend_rooms
                if str(item.get("id")) != str(record.get("id"))
            ]
            asyncio.create_task(self._fetch_backend_rooms())
            self.render()
            return
        self.data.delete_record(collection, record)
        self.render()

    def _sync_room_availability(self):
        """Update only event-linked local room records, never across events."""
        for room in self.data.rooms:
            event_id = room.get("event_id", room.get("event_fk"))
            if event_id is None:
                continue
            event_name = room.get("event")
            occupants = [
                person for person in self.data.participants
                if person.get("room") == room.get("room")
                and (
                    str(person.get("event_id", person.get("event_fk"))) == str(event_id)
                )
            ]
            room["available"] = len(occupants) < int(room.get("capacity", 0))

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
