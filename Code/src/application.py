"""TriTerminal's imperative controller and role-protected screen actions."""

import asyncio
import datetime
import logging
from zipfile import BadZipFile

import flet as ft
import httpx2 as httpx
import requests
from openpyxl.utils.exceptions import InvalidFileException
from app_state import AppState
from backend.event_queries import create_event as create_backend_event, fetch_events
from backend.form_queries import decode_form_data, fetch_form_summaries, sanitize_form_record
from backend.forms import Forms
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
    manage_activities_screen, manage_areas_screen, manage_events_screen, manage_rooms_screen,
    reports_screen,
)
from views.forms import manage_forms_screen
from views.event_dashboard import event_dashboard
from views.components import PAGE_BG

log = logging.getLogger("app.application")


class TriTerminalApp(NavigationShell):
    def __init__(self, page, auth_service):
        self.page = page
        # Account identity and event operations use the configured backend API.
        self.data = AppState(auth_service)
        self.schedule_events = []
        self.schedule_status = "loading"
        self.schedule_error = None
        self.forms = []
        self.form_importing_ids = set()
        self.forms_service_email = None
        self.forms_email_status = "idle"
        self.forms_email_error = None
        # Temporary test-data mode; disable before connecting this app to real form data.
        self.backend_admin_authorized = True
        self.forms_status = "idle"
        self.forms_error = None
        self.backend_rooms = []
        self.rooms_status = "idle"
        self.rooms_error = None
        self.backend_areas = []
        self.backend_resource_status = {
            "areas": "idle",
            "participants": "idle",
            "activities": "idle",
        }
        self.backend_resource_errors = {
            "areas": None,
            "participants": None,
            "activities": None,
        }
        self.backend_resource_event_ids = {}
        self.current_participant = None
        self.current_participant_status = "idle"
        self.current_participant_error = None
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
        if self.data.role == "participant":
            await self._fetch_current_participant()
        self.render()
        return None

    def navigate(self, screen):
        if screen == "logout":
            self.logout()
            return
        if not self.data.can_access(screen):
            if self.data.role == "admin" and screen in {
                "event_dashboard", "participants", "manage_forms", "manage_areas", "manage_rooms",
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
        if screen == "manage_rooms" and self._backend_data_needs_refresh("rooms"):
            asyncio.create_task(self._fetch_backend_event_data("rooms"))
        if screen == "manage_areas" and self._backend_data_needs_refresh("areas"):
            asyncio.create_task(self._fetch_backend_event_data("areas"))
        if screen in {"participants", "manage_attendance"}:
            if self._backend_data_needs_refresh("participants"):
                self.backend_resource_status["participants"] = "loading"
                self.backend_resource_errors["participants"] = None
                self.data.participants = []
                asyncio.create_task(self._fetch_backend_event_data("participants"))
        if screen == "manage_activities" and self._backend_data_needs_refresh("activities"):
            asyncio.create_task(self._fetch_backend_event_data("activities"))
        if screen == "manage_forms" and self.forms_email_status in {"idle", "error"}:
            self.forms_email_status = "loading"
            self.forms_email_error = None
            asyncio.create_task(self._fetch_forms_service_email())
        if screen == "manage_forms" and self.forms_status in {"blocked", "idle", "error"}:
            self.forms_status = "loading"
            self.forms_error = None
            asyncio.create_task(self._fetch_forms())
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

    async def save_form(self, sheet_url, mapping):
        """Create a Forms model and persist it using POST /forms."""
        event = self.data.selected_event
        if event is None:
            self.notify("Select an event before creating a form.", "Event required")
            return False
        if not self.backend_admin_authorized:
            self.notify("Form creation is disabled for this session.", "Not authorized")
            return False
        current_user = self.data.current_user or {}
        user_fk = current_user.get("id_pk")
        if user_fk is None:
            self.notify("The signed-in user has no backend ID.", "Account unavailable")
            return False

        form = Forms(
            user_fk=user_fk,
            drive_url=sheet_url,
            data=mapping,
            event_fk=event.get("id"),
        )
        try:
            saved_record = await form.save_async()
            if not isinstance(saved_record, dict) or saved_record.get("id_pk") is None:
                raise RuntimeError("The backend did not return the saved form ID.")
            summary = sanitize_form_record({**form.to_json(), **saved_record})
        except (httpx.HTTPError, ValueError, RuntimeError) as error:
            log.exception("Unable to create form in the backend")
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.notify(f"The form could not be saved to the backend: {detail}", "Backend error")
            return False

        self.forms = [
            item for item in self.forms
            if str(item.get("id_pk")) != str(summary.get("id_pk"))
        ]
        self.forms.append(summary)
        self.forms_status = "ready"
        self.forms_error = None
        self.render()
        return True

    async def create_participants_from_form(self, form_id):
        """Import participants from a form's sheet without blocking the UI."""
        event = self.data.selected_event
        if event is None:
            self.notify("Select an event before importing participants.", "Event required")
            return False
        if not self.backend_admin_authorized:
            self.notify("Participant import is disabled for this session.", "Not authorized")
            return False

        form_summary = next(
            (item for item in self.forms if str(item.get("id_pk")) == str(form_id)),
            None,
        )
        if form_summary is None or str(form_summary.get("event_fk")) != str(event.get("id")):
            self.notify("This form is not available for the selected event.", "Form unavailable")
            return False
        if str(form_id) in self.form_importing_ids:
            return False

        self.form_importing_ids.add(str(form_id))
        self.render()
        try:
            record = await request_json(
                "GET",
                f"{API_BASE_URL.rstrip('/')}/forms/{form_id}",
            )
            if not isinstance(record, dict) or str(record.get("id_pk")) != str(form_id):
                raise ValueError("The forms endpoint returned an invalid form record.")
            if str(record.get("event_fk")) != str(event.get("id")):
                raise ValueError("The form does not belong to the selected event.")

            mapping = decode_form_data(record.get("data"))
            if (
                not isinstance(mapping, dict)
                or not isinstance(mapping.get("name"), str)
                or not isinstance(mapping.get("email"), str)
                or not isinstance(record.get("drive_url"), str)
                or not record["drive_url"].strip()
            ):
                raise ValueError("The form is missing a valid sheet URL or column mapping.")

            form = Forms(
                user_fk=record.get("user_fk"),
                drive_url=record["drive_url"],
                data=mapping,
                id_pk=record["id_pk"],
                event_fk=record["event_fk"],
            )
            imported = await asyncio.to_thread(form.create_participant)
            if not isinstance(imported, list):
                raise ValueError("The form import returned an invalid result.")

            same_event_selected = (
                str((self.data.selected_event or {}).get("id")) == str(event.get("id"))
            )
            if same_event_selected:
                await self._fetch_backend_event_data("participants")
            if same_event_selected and self.backend_resource_status.get("participants") == "error":
                self.notify(
                    f"Processed {len(imported)} participants, but the participant list could not be refreshed.",
                    "Import completed with a warning",
                )
            else:
                self.notify(
                    f"Processed {len(imported)} participants from Form #{form_id}.",
                    "Import complete",
                )
            return True
        except (
            httpx.HTTPError,
            requests.exceptions.RequestException,
            ValueError,
            RuntimeError,
            OSError,
            BadZipFile,
            InvalidFileException,
        ) as error:
            log.exception("Unable to import participants from form %s", form_id)
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.notify(f"Participants could not be imported: {detail}", "Import failed")
            return False
        finally:
            self.form_importing_ids.discard(str(form_id))
            if self.data.screen == "manage_forms":
                self.render()

    @staticmethod
    async def _fetch_backend_list(resource):
        records = await request_json("GET", f"{API_BASE_URL.rstrip('/')}/{resource}")
        if not isinstance(records, list) or any(not isinstance(record, dict) for record in records):
            raise ValueError(f"The {resource} endpoint returned an invalid list.")
        return records

    @staticmethod
    def _normalize_backend_area(record):
        area_id = record.get("id_pk")
        location = str(record.get("location") or f"Area {area_id}")
        return {
            "id": area_id,
            "event_id": record.get("event_fk"),
            "location": location,
            "description": record.get("description") or "",
            "option": f"{location} (Area #{area_id})",
        }

    def _area_for_id(self, area_id):
        return next(
            (area for area in self.backend_areas if str(area.get("id")) == str(area_id)),
            None,
        )

    def _event_areas(self):
        event_id = (self.data.selected_event or {}).get("id")
        return [
            area for area in self.backend_areas
            if str(area.get("event_id")) == str(event_id)
        ]

    def _invalidate_area_dependents(self):
        self.rooms_status = "idle"
        self.rooms_error = None
        self.backend_resource_event_ids.pop("rooms", None)
        for resource in ("participants", "activities"):
            self.backend_resource_status[resource] = "idle"
            self.backend_resource_errors[resource] = None
            self.backend_resource_event_ids.pop(resource, None)

    def _event_name(self, event_id):
        events = [*self.schedule_events]
        if self.data.selected_event:
            events.append(self.data.selected_event)
        event = next((item for item in events if str(item.get("id")) == str(event_id)), None)
        return event.get("name", "Unknown event") if event else "Unknown event"

    def _normalize_backend_room(self, record):
        area = self._area_for_id(record.get("area_fk"))
        room_type = str(record.get("type") or "Unspecified room")
        building = area["location"] if area else "Unknown area"
        room_id = record.get("id_pk")
        return {
            "id": room_id,
            "room": room_type,
            "building": building,
            "option": f"{room_type} · {building} (Room #{room_id})",
            "area": area["option"] if area else "",
            "area_fk": record.get("area_fk"),
            "event_id": area.get("event_id") if area else None,
            "description": record.get("description") or "",
        }

    def _normalize_backend_participant(self, record):
        room = next(
            (item for item in self.backend_rooms
             if str(item.get("id")) == str(record.get("room_fk"))),
            None,
        )
        return {
            "id": record.get("id_pk"),
            "event_id": record.get("event_fk"),
            "event": self._event_name(record.get("event_fk")),
            "user_fk": record.get("user_fk"),
            "room_fk": record.get("room_fk"),
            "room": room["room"] if room else "Unassigned",
            "room_option": room["option"] if room else "Unassigned",
            "name": record.get("name") or "",
            "email": record.get("email") or "",
            "phone": record.get("phone"),
            "checkin": record.get("checkin"),
            "checkout": record.get("checkout"),
            "extra_info": record.get("extra_info"),
        }

    def _normalize_backend_activity(self, record):
        area = self._area_for_id(record.get("area_fk"))
        description = record.get("description") or ""
        activity_id = record.get("id_pk")
        name = str(record.get("name") or f"Activity #{activity_id}")
        return {
            "id": activity_id,
            "event_id": area.get("event_id") if area else None,
            "area_fk": record.get("area_fk"),
            "area": area["option"] if area else "",
            "name": name,
            "activity": name,
            "description": description,
        }

    def _backend_data_needs_refresh(self, resource):
        event_id = (self.data.selected_event or {}).get("id")
        if resource == "rooms":
            status = self.rooms_status
        else:
            status = self.backend_resource_status[resource]
        return (
            status in {"idle", "error"}
            or str(self.backend_resource_event_ids.get(resource)) != str(event_id)
        )

    async def _fetch_backend_event_data(self, resource):
        event = self.data.selected_event
        if event is None:
            return
        event_id = event.get("id")
        self.backend_resource_event_ids[resource] = event_id
        if resource == "rooms":
            self.rooms_status = "loading"
            self.rooms_error = None
            self.data.rooms = []
            self.backend_rooms = []
        else:
            self.backend_resource_status[resource] = "loading"
            self.backend_resource_errors[resource] = None
            setattr(self.data, resource, [])
        self.backend_resource_event_ids[resource] = event_id
        self.render()

        try:
            area_records = await self._fetch_backend_list("area")
            room_records = None
            participant_records = None
            activity_records = None
            if resource in {"rooms", "participants"}:
                room_records = await self._fetch_backend_list("rooms")
            if resource == "participants":
                participant_records = await self._fetch_backend_list("participants")
            elif resource == "activities":
                activity_records = await self._fetch_backend_list("activities")
            if str((self.data.selected_event or {}).get("id")) != str(event_id):
                return

            self.backend_areas = [
                self._normalize_backend_area(record) for record in area_records
            ]
            self.data.areas = self.backend_areas
            self.backend_resource_status["areas"] = "ready"
            self.backend_resource_errors["areas"] = None
            self.backend_resource_event_ids["areas"] = event_id
            if room_records is not None:
                self.backend_rooms = [
                    self._normalize_backend_room(record) for record in room_records
                ]
                self.data.rooms = self.backend_rooms
                self.rooms_status = "ready"
                self.rooms_error = None
                self.backend_resource_event_ids["rooms"] = event_id
            if participant_records is not None:
                self.data.participants = [
                    self._normalize_backend_participant(record)
                    for record in participant_records
                    if str(record.get("event_fk")) == str(event_id)
                ]
            if activity_records is not None:
                self.data.activities = [
                    self._normalize_backend_activity(record)
                    for record in activity_records
                    if str(
                        (self._area_for_id(record.get("area_fk")) or {}).get("event_id")
                    ) == str(event_id)
                ]
        except (httpx.HTTPError, ValueError) as error:
            if str((self.data.selected_event or {}).get("id")) != str(event_id):
                return
            log.exception("Unable to load backend %s", resource)
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            message = f"Unable to load {resource} from the backend: {detail}"
            if resource == "rooms":
                self.backend_rooms = []
                self.data.rooms = []
                self.rooms_status = "error"
                self.rooms_error = message
            else:
                setattr(self.data, resource, [])
                self.backend_resource_status[resource] = "error"
                self.backend_resource_errors[resource] = message
        else:
            if resource == "rooms":
                self.rooms_status = "ready"
                self.rooms_error = None
            else:
                self.backend_resource_status[resource] = "ready"
                self.backend_resource_errors[resource] = None
        if self.data.screen in {
            "participants", "manage_attendance", "manage_areas", "manage_rooms",
            "manage_activities",
        }:
            self.render()

    async def retry_backend_rooms(self):
        await self._fetch_backend_event_data("rooms")

    async def retry_backend_areas(self):
        await self._fetch_backend_event_data("areas")

    async def retry_backend_participants(self):
        await self._fetch_backend_event_data("participants")

    async def retry_backend_activities(self):
        await self._fetch_backend_event_data("activities")

    async def retry_forms(self):
        """Retry loading form summaries when the current test-mode gate permits."""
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
        """Load sanitized form summaries when the current gate permits."""
        if not self.backend_admin_authorized:
            self.forms_status = "blocked"
            self.forms_error = (
                "Live forms are paused until the backend verifies administrator permissions. "
                "No registration data has been loaded."
            )
            if self.data.screen == "manage_forms":
                self.render()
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
        self.current_participant = None
        self.current_participant_status = "idle"
        self.current_participant_error = None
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
            if self.current_participant_status == "idle":
                asyncio.create_task(self._fetch_current_participant())
            return attendance_screen(
                self.current_participant,
                self.current_participant_status,
                self.current_participant_error,
                self.toggle_attendance,
                self._fetch_current_participant,
            )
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
                status=self.backend_resource_status["participants"],
                error=self.backend_resource_errors["participants"],
                on_retry=self.retry_backend_participants,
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
            return manage_forms_screen(
                self.page, self.data.selected_event, scoped_forms,
                status=self.forms_status, error=self.forms_error, on_retry=self.retry_forms,
                service_email=self.forms_service_email, email_status=self.forms_email_status,
                email_error=self.forms_email_error, on_retry_email=self.retry_forms_service_email,
                on_create=self.save_form,
                on_import=self.create_participants_from_form,
                importing_form_ids=self.form_importing_ids,
            )
        if screen == "manage_rooms":
            return manage_rooms_screen(
                self._event_records("rooms"),
                self._event_areas(),
                self.page,
                lambda record: self.save_record("rooms", record),
                lambda record: self.delete_record("rooms", record),
                status=self.rooms_status,
                error=self.rooms_error,
                on_retry=self.retry_backend_rooms,
            )
        if screen == "manage_areas":
            return manage_areas_screen(
                self._event_areas(),
                self.page,
                lambda record: self.save_record("areas", record),
                lambda record: self.delete_record("areas", record),
                status=self.backend_resource_status["areas"],
                error=self.backend_resource_errors["areas"],
                on_retry=self.retry_backend_areas,
            )
        if screen == "manage_activities":
            scoped_activities = self._event_records("activities")
            selected_name = self.data.selected_event.get("name") if self.data.selected_event else None
            return manage_activities_screen(scoped_activities, self._event_areas(), self.page,
                lambda record: self.save_record("activities", record),
                lambda record: self.delete_record("activities", record), selected_name,
                status=self.backend_resource_status["activities"],
                error=self.backend_resource_errors["activities"],
                on_retry=self.retry_backend_activities)
        if screen == "manage_announcements":
            return manage_announcements_screen(self.data.announcements, self.page,
                lambda record: self.save_record("announcements", record), lambda record: self.delete_record("announcements", record))
        if screen == "manage_attendance":
            scoped_participants = self._event_records("participants")
            return manage_attendance_screen(
                scoped_participants,
                self.toggle_participant_attendance, self.data.selected_event,
                status=self.backend_resource_status["participants"],
                error=self.backend_resource_errors["participants"],
                on_retry=self.retry_backend_participants,
            )
        if screen == "reports" and self.data.selected_event:
            scoped_participants = self._event_records("participants")
            scoped_rooms = self._event_records("rooms")
            scoped_announcements = self._event_records("announcements")
            scoped_attendance = {
                str(person.get("email") or "").lower(): (
                    bool(person.get("checkin")) and not bool(person.get("checkout"))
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

    async def _fetch_current_participant(self):
        self.current_participant_status = "loading"
        self.current_participant_error = None
        if self.data.screen == "attendance":
            self.render()

        user = self.data.current_user or {}
        user_id = user.get("id_pk")
        email = str(user.get("email") or self.data.profile.get("email") or "").strip().lower()
        try:
            participants = await self._fetch_backend_list("participants")
            self.current_participant = next(
                (
                    participant for participant in participants
                    if user_id is not None
                    and str(participant.get("user_fk")) == str(user_id)
                ),
                None,
            )
            if self.current_participant is None and email:
                self.current_participant = next(
                    (
                        participant for participant in participants
                        if str(participant.get("email") or "").strip().lower() == email
                    ),
                    None,
                )
        except (httpx.HTTPError, ValueError) as error:
            log.exception("Unable to load the signed-in participant record")
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.current_participant = None
            self.current_participant_error = (
                f"Unable to load your attendance record: {detail}"
            )
            self.current_participant_status = "error"
        else:
            self.current_participant_status = "ready"

        if self.data.screen == "attendance":
            self.render()

    async def toggle_attendance(self):
        if self.current_participant_status in {"idle", "error"}:
            await self._fetch_current_participant()
        participant = self.current_participant
        if self.current_participant_status != "ready":
            return False
        if participant is None:
            self.notify(
                "No participant record is linked to this account. Contact the event administrator.",
                "Participant record unavailable",
            )
            return False

        checkin = participant.get("checkin")
        checkout = participant.get("checkout")
        if not checkin:
            field = "checkin"
            message = "You are now checked in."
        elif not checkout:
            field = "checkout"
            message = "You have checked out successfully."
        else:
            self.notify("This participant has already checked out.", "Attendance updated")
            return False

        participant_id = participant.get("id_pk")
        if participant_id is None:
            self.notify(
                "Your participant record has no backend ID and cannot be updated.",
                "Attendance unavailable",
            )
            return False

        attendance_date = datetime.date.today()
        previous_value = participant.get(field)
        participant[field] = attendance_date

        payload = {
            "event_fk": participant.get("event_fk"),
            "user_fk": participant.get("user_fk"),
            "room_fk": participant.get("room_fk"),
            "name": participant.get("name"),
            "email": participant.get("email"),
            "phone": participant.get("phone"),
            "checkin": (
                attendance_date.isoformat() if field == "checkin"
                else self._attendance_date_payload(participant.get("checkin"))
            ),
            "checkout": (
                attendance_date.isoformat() if field == "checkout"
                else self._attendance_date_payload(participant.get("checkout"))
            ),
            "extra_info": participant.get("extra_info"),
        }
        self.current_participant_status = "saving"
        self.render()
        try:
            saved = await request_json(
                "PUT",
                f"{API_BASE_URL.rstrip('/')}/participants/{participant_id}",
                json=payload,
            )
            if not isinstance(saved, dict):
                raise ValueError("The participants endpoint returned an invalid record.")
            if saved.get("id_pk") is None:
                saved["id_pk"] = participant_id
            self.current_participant = {**participant, **saved, field: attendance_date}
            self.current_participant_status = "ready"
            email = str(participant.get("email") or "").lower()
            if email:
                self.data.attendance[email] = field == "checkin"
        except (httpx.HTTPError, ValueError, RuntimeError) as error:
            participant[field] = previous_value
            self.current_participant_status = "ready"
            self.render()
            log.exception("Unable to save participant attendance")
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.notify(f"Attendance could not be saved: {detail}", "Backend error")
            return False

        self.notify(message)
        self.render()
        return True

    @staticmethod
    def _event_attendance_key(participant, event_id):
        return f"{event_id}:{str(participant.get('email') or '').lower()}"

    @staticmethod
    def _attendance_date_payload(value):
        if isinstance(value, (datetime.date, datetime.datetime)):
            return value.isoformat()
        return value

    async def toggle_participant_attendance(self, participant):
        event_id = (self.data.selected_event or {}).get("id")
        if event_id is None or str(participant.get("event_id")) != str(event_id):
            self.notify("This participant is not assigned to the selected event.", "Attendance unavailable")
            return False
        participant_id = participant.get("id")
        if participant_id is None:
            self.notify("This participant has no backend ID and cannot be updated.", "Attendance unavailable")
            return False
        if participant.get("attendance_saving"):
            return False

        checkin = participant.get("checkin")
        checkout = participant.get("checkout")
        if not checkin:
            field = "checkin"
            message = f'{participant.get("name") or "Participant"} checked in.'
        elif not checkout:
            field = "checkout"
            message = f'{participant.get("name") or "Participant"} checked out.'
        else:
            self.notify("This participant has already checked out.", "Attendance updated")
            return False

        attendance_date = datetime.date.today()
        previous_value = participant.get(field)
        participant[field] = attendance_date
        participant["attendance_saving"] = True
        payload = {
            "event_fk": participant.get("event_id"),
            "user_fk": participant.get("user_fk"),
            "room_fk": participant.get("room_fk"),
            "name": participant.get("name"),
            "email": participant.get("email"),
            "phone": participant.get("phone"),
            "checkin": (
                attendance_date.isoformat() if field == "checkin"
                else self._attendance_date_payload(participant.get("checkin"))
            ),
            "checkout": (
                attendance_date.isoformat() if field == "checkout"
                else self._attendance_date_payload(participant.get("checkout"))
            ),
            "extra_info": participant.get("extra_info"),
        }
        self.render()
        try:
            saved = await request_json(
                "PUT",
                f"{API_BASE_URL.rstrip('/')}/participants/{participant_id}",
                json=payload,
            )
            if not isinstance(saved, dict):
                raise ValueError("The participants endpoint returned an invalid record.")
        except (httpx.HTTPError, ValueError, RuntimeError) as error:
            participant[field] = previous_value
            participant.pop("attendance_saving", None)
            self.render()
            log.exception("Unable to save participant attendance")
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.notify(f"Attendance could not be saved: {detail}", "Backend error")
            return False

        participant.pop("attendance_saving", None)
        key = self._event_attendance_key(participant, event_id)
        self.data.attendance[key] = field == "checkin"
        self.notify(message, "Attendance updated")
        self.render()
        return True

    async def save_participant(self, participant):
        if self.data.selected_event is None:
            self.notify("Select an event before changing its participant list.", "Event required")
            return False
        participant = dict(participant)
        room_number = participant.get("room") or "Unassigned"
        room = next(
            (item for item in self._event_records("rooms")
             if item.get("option", item["room"]) == room_number),
            None,
        ) if room_number != "Unassigned" else None
        if room_number != "Unassigned" and room is None:
            self.notify("Select a room belonging to this event.", "Room unavailable")
            return False

        existing = next(
            (item for item in self._event_records("participants")
             if str(item.get("id")) == str(participant.get("id"))),
            None,
        )
        event_id = self.data.selected_event.get("id")
        payload = {
            "event_fk": event_id,
            "user_fk": existing.get("user_fk") if existing else None,
            "room_fk": room.get("id") if room else None,
            "name": participant["name"],
            "email": participant["email"],
            "phone": existing.get("phone") if existing else None,
            "checkin": existing.get("checkin") if existing else None,
            "checkout": existing.get("checkout") if existing else None,
            "extra_info": existing.get("extra_info") if existing else None,
        }
        participant_id = existing.get("id") if existing else None
        method = "PUT" if participant_id is not None else "POST"
        url = f"{API_BASE_URL.rstrip('/')}/participants"
        if participant_id is not None:
            url = f"{url}/{participant_id}"
        try:
            saved = await request_json(method, url, json=payload)
            if not isinstance(saved, dict):
                raise ValueError("The participants endpoint returned an invalid record.")
            if saved.get("id_pk") is None:
                if participant_id is None:
                    raise RuntimeError("The backend did not return the new participant ID.")
                saved["id_pk"] = participant_id
            normalized = self._normalize_backend_participant({**payload, **saved})
        except (httpx.HTTPError, ValueError, RuntimeError) as error:
            log.exception("Unable to save participant to the backend")
            detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
            self.notify(f"The participant could not be saved: {detail}", "Backend error")
            return False

        self.data.participants = [
            item for item in self.data.participants
            if str(item.get("id")) != str(normalized.get("id"))
        ]
        self.data.participants.append(normalized)
        self.render()
        return True

    async def delete_participant(self, participant):
        participant_id = participant.get("id")
        if participant_id is None:
            self.notify("This participant has no backend ID and cannot be deleted.", "Invalid participant")
            return False
        try:
            await request_json(
                "DELETE",
                f"{API_BASE_URL.rstrip('/')}/participants/{participant_id}",
            )
        except httpx.HTTPError as error:
            log.exception("Unable to delete participant from the backend")
            self.notify(
                f"The participant could not be deleted: {response_detail(error)}",
                "Backend error",
            )
            return False
        self.data.participants = [
            item for item in self.data.participants
            if str(item.get("id")) != str(participant_id)
        ]
        self.render()
        return True

    async def save_record(self, collection, record):
        record = dict(record)
        if collection in {"areas", "rooms", "activities"}:
            if self.data.selected_event is None:
                self.notify("Select an event before editing event-specific data.", "Event required")
                return False
            if collection == "areas":
                record_id = record.get("id")
                if (
                    record_id is not None
                    and not any(
                        str(area.get("id")) == str(record_id)
                        for area in self._event_areas()
                    )
                ):
                    self.notify("This area does not belong to the selected event.", "Area unavailable")
                    return False
                resource = "areas"
                endpoint = "area"
                payload = {
                    "event_fk": self.data.selected_event.get("id"),
                    "location": str(record.get("location") or "").strip(),
                    "description": (record.get("description") or "").strip(),
                }
                if not payload["location"]:
                    self.notify("Enter a name or location for the area.", "Invalid area")
                    return False
            else:
                area = next(
                    (item for item in self._event_areas()
                     if item["option"] == record.get("area")),
                    None,
                )
                if area is None:
                    self.notify("Select an area assigned to this event.", "Area unavailable")
                    return False
            if collection == "rooms":
                resource = "rooms"
                endpoint = "rooms"
                payload = {
                    "area_fk": area["id"],
                    "type": str(record.get("room") or "").strip(),
                    "description": (record.get("description") or "").strip() or None,
                }
            elif collection == "activities":
                name = str(record.get("name") or "").strip()
                if not name:
                    self.notify("Enter a name for the activity.", "Invalid activity")
                    return False
                resource = "activities"
                endpoint = "activities"
                payload = {
                    "name": name,
                    "area_fk": area["id"],
                    "description": (record.get("description") or "").strip() or None,
                }
            if collection == "rooms" and not payload["type"]:
                self.notify("Enter a value for the required backend fields.", "Invalid record")
                return False
            record_id = record.get("id")
            method = "PUT" if record_id is not None else "POST"
            url = f"{API_BASE_URL.rstrip('/')}/{endpoint}"
            if record_id is not None:
                url = f"{url}/{record_id}"
            try:
                saved = await request_json(method, url, json=payload)
                if not isinstance(saved, dict):
                    if record_id is None:
                        raise ValueError(f"The {resource} endpoint returned an invalid record.")
                    saved = {"id_pk": record_id, **payload}
                if saved.get("id_pk") is None:
                    raise RuntimeError(f"The backend did not return the {resource} ID.")
            except (httpx.HTTPError, ValueError, RuntimeError) as error:
                log.exception("Unable to save %s to the backend", resource)
                detail = response_detail(error) if isinstance(error, httpx.HTTPError) else str(error)
                self.notify(f"The {resource[:-1]} could not be saved: {detail}", "Backend error")
                return False

            if resource == "rooms":
                normalized = self._normalize_backend_room({**payload, **saved})
                self.backend_rooms = [
                    item for item in self.backend_rooms
                    if str(item.get("id")) != str(normalized.get("id"))
                ]
                self.backend_rooms.append(normalized)
                self.data.rooms = self.backend_rooms
            elif resource == "areas":
                normalized = self._normalize_backend_area({**payload, **saved})
                self.backend_areas = [
                    item for item in self.backend_areas
                    if str(item.get("id")) != str(normalized.get("id"))
                ]
                self.backend_areas.append(normalized)
                self.data.areas = self.backend_areas
                self.backend_resource_status["areas"] = "ready"
                self.backend_resource_errors["areas"] = None
                self.backend_resource_event_ids["areas"] = self.data.selected_event.get("id")
                self._invalidate_area_dependents()
            else:
                normalized = self._normalize_backend_activity({**payload, **saved})
                self.data.activities = [
                    item for item in self.data.activities
                    if str(item.get("id")) != str(normalized.get("id"))
                ]
                self.data.activities.append(normalized)
        else:
            self.data.save_record(collection, record)
        self.render()
        return True

    async def delete_record(self, collection, record):
        if collection in {"areas", "rooms", "activities"}:
            endpoint = {"areas": "area", "rooms": "rooms", "activities": "activities"}[collection]
            record_id = record.get("id")
            if record_id is None:
                self.notify("This record has no backend ID and cannot be deleted.", "Invalid record")
                return False
            if collection == "areas" and not any(
                str(area.get("id")) == str(record_id)
                for area in self._event_areas()
            ):
                self.notify("This area does not belong to the selected event.", "Area unavailable")
                return False
            try:
                await request_json(
                    "DELETE",
                    f"{API_BASE_URL.rstrip('/')}/{endpoint}/{record_id}",
                )
            except httpx.HTTPError as error:
                log.exception("Unable to delete %s from the backend", collection)
                self.notify(
                    f"The {collection[:-1]} could not be deleted: {response_detail(error)}",
                    "Backend error",
                )
                return False
            if collection == "rooms":
                self.backend_rooms = [
                    item for item in self.backend_rooms
                    if str(item.get("id")) != str(record_id)
                ]
                self.data.rooms = self.backend_rooms
            elif collection == "areas":
                self.backend_areas = [
                    item for item in self.backend_areas
                    if str(item.get("id")) != str(record_id)
                ]
                self.data.areas = self.backend_areas
                self.backend_resource_status["areas"] = "ready"
                self.backend_resource_errors["areas"] = None
                self.backend_resource_event_ids["areas"] = (
                    (self.data.selected_event or {}).get("id")
                )
                self._invalidate_area_dependents()
            else:
                self.data.activities = [
                    item for item in self.data.activities
                    if str(item.get("id")) != str(record_id)
                ]
        elif collection == "participants":
            return await self.delete_participant(record)
        else:
            self.data.delete_record(collection, record)
        self.render()
        return True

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
