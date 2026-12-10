import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock, patch

from application import TriTerminalApp
from backend.activity import Activity
from views.forms import manage_forms_screen


class ActivityModelTests(unittest.TestCase):
    def test_activity_serializes_required_name(self):
        activity = Activity(area_fk=3, name="Opening keynote")

        self.assertEqual(activity.to_json(), {
            "id_pk": None,
            "area_fk": 3,
            "name": "Opening keynote",
            "description": None,
        })

    def test_activity_save_rejects_missing_name(self):
        activity = Activity(area_fk=3)

        with self.assertRaisesRegex(ValueError, "Activity name is required"):
            activity.save()


class EventCreationTests(unittest.IsolatedAsyncioTestCase):
    async def test_create_event_sends_naive_utc_timestamps(self):
        app = TriTerminalApp.__new__(TriTerminalApp)
        app.data = SimpleNamespace(current_user={"id_pk": 7}, role="admin")
        app.schedule_events = []
        start_time = "2026-12-11T14:00"
        end_time = "2026-12-12T11:59"

        with (
            patch("application.create_backend_event", new=AsyncMock()) as create_event,
            patch("application.fetch_events", new=AsyncMock(return_value=[])),
        ):
            result = await app.create_event(
                "Hackathon",
                start_time,
                end_time,
                "UPRB-CCT",
            )

        self.assertIsNone(result)
        payload = create_event.await_args.kwargs
        expected_start = (
            datetime.datetime.fromisoformat(start_time)
            .astimezone(datetime.timezone.utc)
            .replace(tzinfo=None)
        )
        expected_end = (
            datetime.datetime.fromisoformat(end_time)
            .astimezone(datetime.timezone.utc)
            .replace(tzinfo=None)
        )
        self.assertEqual(datetime.datetime.fromisoformat(payload["start_time"]), expected_start)
        self.assertEqual(datetime.datetime.fromisoformat(payload["end_time"]), expected_end)
        self.assertIsNone(datetime.datetime.fromisoformat(payload["created_date"]).tzinfo)


class BackendEventCrudTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            selected_event={"id": 5, "name": "Test Event"},
            participants=[],
            rooms=[],
            activities=[],
        )
        self.app.schedule_events = [{"id": 5, "name": "Test Event"}]
        self.app.backend_areas = [{
            "id": 9,
            "event_id": 5,
            "location": "Main Hall",
            "description": "Test area",
            "option": "Main Hall (Area #9)",
        }]
        self.app.backend_rooms = []
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_participant_create_sends_backend_foreign_keys(self):
        room = {
            "id": 12,
            "room": "Bedroom",
            "option": "Bedroom · Main Hall (Room #12)",
            "event_id": 5,
        }
        self.app.backend_rooms = [room]
        self.app.data.rooms = [room]
        with patch(
            "application.request_json",
            new=AsyncMock(return_value={"id_pk": 21}),
        ) as request:
            result = await self.app.save_participant({
                "id": None,
                "name": "Test User",
                "email": "test@example.com",
                "room": "Bedroom · Main Hall (Room #12)",
            })

        self.assertTrue(result)
        self.assertEqual(request.await_args.args[0], "POST")
        payload = request.await_args.kwargs["json"]
        self.assertEqual(payload["event_fk"], 5)
        self.assertEqual(payload["room_fk"], 12)
        self.assertEqual(self.app.data.participants[0]["id"], 21)

    async def test_room_create_sends_only_supported_api_fields(self):
        with patch(
            "application.request_json",
            new=AsyncMock(return_value={"id_pk": 31}),
        ) as request:
            result = await self.app.save_record("rooms", {
                "room": "Bedroom",
                "area": "Main Hall (Area #9)",
                "description": "",
            })

        self.assertTrue(result)
        payload = request.await_args.kwargs["json"]
        self.assertEqual(payload, {
            "area_fk": 9,
            "type": "Bedroom",
            "description": None,
        })
        self.assertEqual(self.app.data.rooms[0]["id"], 31)

    async def test_activity_create_includes_required_name_and_area(self):
        with patch(
            "application.request_json",
            new=AsyncMock(return_value={"id_pk": 41}),
        ) as request:
            result = await self.app.save_record("activities", {
                "name": "Opening keynote",
                "area": "Main Hall (Area #9)",
                "description": "Opening activity",
            })

        self.assertTrue(result)
        self.assertEqual(request.await_args.args[0], "POST")
        self.assertEqual(request.await_args.kwargs["json"], {
            "name": "Opening keynote",
            "area_fk": 9,
            "description": "Opening activity",
        })
        self.assertEqual(self.app.data.activities[0]["id"], 41)

    async def test_activity_create_rejects_missing_name(self):
        with patch("application.request_json", new=AsyncMock()) as request:
            result = await self.app.save_record("activities", {
                "name": "  ",
                "area": "Main Hall (Area #9)",
                "description": "",
            })

        self.assertFalse(result)
        request.assert_not_awaited()
        self.app.notify.assert_called_once_with("Enter a name for the activity.", "Invalid activity")


class BackendAreaCrudTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            selected_event={"id": 5, "name": "Test Event"},
            areas=[],
            rooms=[],
            participants=[],
            activities=[],
        )
        self.app.backend_areas = [{
            "id": 9,
            "event_id": 5,
            "location": "Main Hall",
            "description": "Original description",
            "option": "Main Hall (Area #9)",
        }]
        self.app.backend_rooms = []
        self.app.rooms_status = "ready"
        self.app.rooms_error = None
        self.app.backend_resource_status = {
            "areas": "ready",
            "participants": "ready",
            "activities": "ready",
        }
        self.app.backend_resource_errors = {
            "areas": None,
            "participants": None,
            "activities": None,
        }
        self.app.backend_resource_event_ids = {
            "areas": 5,
            "participants": 5,
            "activities": 5,
            "rooms": 5,
        }
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_area_create_posts_event_and_area_fields(self):
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch(
                "application.request_json",
                new=AsyncMock(return_value={"id_pk": 10}),
            ) as request,
        ):
            result = await self.app.save_record("areas", {
                "location": "Auditorium",
                "description": "Main presentations",
            })

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, ("POST", "https://api.example/area"))
        self.assertEqual(request.await_args.kwargs["json"], {
            "event_fk": 5,
            "location": "Auditorium",
            "description": "Main presentations",
        })
        self.assertEqual(self.app.backend_areas[-1]["id"], 10)
        self.assertEqual(self.app.backend_resource_status["areas"], "ready")
        self.assertEqual(self.app.backend_resource_status["participants"], "idle")
        self.assertEqual(self.app.rooms_status, "idle")

    async def test_area_update_uses_put_and_preserves_area_id(self):
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch(
                "application.request_json",
                new=AsyncMock(return_value={"id_pk": 9}),
            ) as request,
        ):
            result = await self.app.save_record("areas", {
                "id": 9,
                "location": "Updated Hall",
                "description": "",
            })

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, ("PUT", "https://api.example/area/9"))
        self.assertEqual(request.await_args.kwargs["json"], {
            "event_fk": 5,
            "location": "Updated Hall",
            "description": "",
        })
        self.assertEqual(len(self.app.backend_areas), 1)
        self.assertEqual(self.app.backend_areas[0]["location"], "Updated Hall")

    async def test_area_delete_calls_backend_and_removes_cached_record(self):
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch("application.request_json", new=AsyncMock()) as request,
        ):
            result = await self.app.delete_record("areas", self.app.backend_areas[0])

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, ("DELETE", "https://api.example/area/9"))
        self.assertEqual(self.app.backend_areas, [])
        self.assertEqual(self.app.data.areas, [])


class ParticipantAttendanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            current_user={"id_pk": 7, "email": "participant@example.com"},
            profile={"email": "participant@example.com"},
            screen="attendance",
            attendance={},
        )
        self.app.current_participant = {
            "id_pk": 21,
            "event_fk": 5,
            "user_fk": 7,
            "room_fk": None,
            "name": "Test User",
            "email": "participant@example.com",
            "phone": None,
            "checkin": None,
            "checkout": None,
            "extra_info": None,
        }
        self.app.current_participant_status = "ready"
        self.app.current_participant_error = None
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_check_in_saves_a_date_to_the_backend_participant(self):
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch(
                "application.request_json",
                new=AsyncMock(return_value={"id_pk": 21}),
            ) as request,
        ):
            result = await self.app.toggle_attendance()

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, (
            "PUT",
            "https://api.example/participants/21",
        ))
        payload = request.await_args.kwargs["json"]
        checkin_date = self.app.current_participant["checkin"]
        self.assertIsInstance(checkin_date, datetime.date)
        self.assertEqual(payload["checkin"], checkin_date.isoformat())
        self.assertIsNone(payload["checkout"])
        self.assertEqual(self.app.current_participant["id_pk"], 21)
        self.app.notify.assert_called_once_with("You are now checked in.")

    async def test_failed_check_in_restores_the_participant_record(self):
        with patch(
            "application.request_json",
            new=AsyncMock(side_effect=ValueError("invalid backend response")),
        ):
            result = await self.app.toggle_attendance()

        self.assertFalse(result)
        self.assertIsNone(self.app.current_participant["checkin"])
        self.app.notify.assert_called_once()

    async def test_check_out_serializes_the_existing_checkin_date(self):
        self.app.current_participant["checkin"] = datetime.date(2026, 12, 9)
        with patch(
            "application.request_json",
            new=AsyncMock(return_value={"id_pk": 21}),
        ) as request:
            result = await self.app.toggle_attendance()

        self.assertTrue(result)
        payload = request.await_args.kwargs["json"]
        self.assertEqual(payload["checkin"], "2026-12-09")
        self.assertIsInstance(self.app.current_participant["checkout"], datetime.date)


class AdminAttendanceTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            selected_event={"id": 5, "name": "Hackathon"},
            attendance={},
        )
        self.participant = {
            "id": 21,
            "event_id": 5,
            "user_fk": 7,
            "room_fk": None,
            "name": "Test User",
            "email": "participant@example.com",
            "phone": None,
            "checkin": None,
            "checkout": None,
            "extra_info": None,
        }
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_admin_check_in_persists_participant_date_to_backend(self):
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch(
                "application.request_json",
                new=AsyncMock(return_value={"id_pk": 21}),
            ) as request,
        ):
            result = await self.app.toggle_participant_attendance(self.participant)

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, (
            "PUT",
            "https://api.example/participants/21",
        ))
        checkin_date = self.participant["checkin"]
        self.assertIsInstance(checkin_date, datetime.date)
        self.assertEqual(request.await_args.kwargs["json"]["checkin"], checkin_date.isoformat())
        self.assertNotIn("locally", self.app.notify.call_args.args[0])

    async def test_failed_admin_check_in_restores_participant_date(self):
        with patch(
            "application.request_json",
            new=AsyncMock(side_effect=ValueError("invalid backend response")),
        ):
            result = await self.app.toggle_participant_attendance(self.participant)

        self.assertFalse(result)
        self.assertIsNone(self.participant["checkin"])
        self.assertNotIn("attendance_saving", self.participant)
        self.app.notify.assert_called_once()


class BackendFormCreationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            selected_event={"id": 5, "name": "Test Event"},
            current_user={"id_pk": 7},
            screen="manage_forms",
        )
        self.app.backend_admin_authorized = True
        self.app.forms = []
        self.app.forms_status = "loading"
        self.app.forms_error = None
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_form_create_sends_backend_fields_and_caches_only_summary(self):
        backend_record = {
            "id_pk": 51,
            "user_fk": 7,
            "event_fk": 5,
            "data": {"name": "A", "email": "B"},
            "drive_url": "https://docs.google.com/spreadsheets/d/private-sheet",
        }
        with patch(
            "backend.forms.request_json",
            new=AsyncMock(return_value=backend_record),
        ) as request:
            result = await self.app.save_form(
                "https://docs.google.com/spreadsheets/d/private-sheet",
                {"name": "A", "email": "B"},
            )

        self.assertTrue(result)
        self.assertEqual(request.await_args.args[0], "POST")
        payload = request.await_args.kwargs["json"]
        self.assertEqual(payload["user_fk"], 7)
        self.assertEqual(payload["event_fk"], 5)
        self.assertEqual(payload["data"], {"name": "A", "email": "B"})
        self.assertEqual(payload["drive_url"], backend_record["drive_url"])
        self.assertEqual(self.app.forms, [{
            "id_pk": 51,
            "event_fk": 5,
            "status": "Ready for review",
        }])
        self.assertEqual(self.app.forms_status, "ready")

    async def test_form_create_without_backend_id_is_not_reported_as_success(self):
        with patch(
            "backend.forms.request_json",
            new=AsyncMock(return_value={"event_fk": 5}),
        ), patch("application.log.exception"):
            result = await self.app.save_form(
                "https://docs.google.com/spreadsheets/d/private-sheet",
                {"name": "A", "email": "B"},
            )

        self.assertFalse(result)
        self.assertEqual(self.app.forms, [])
        self.app.notify.assert_called_once()


class BackendFormImportTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.app = TriTerminalApp.__new__(TriTerminalApp)
        self.app.data = SimpleNamespace(
            selected_event={"id": 5, "name": "Test Event"},
            screen="manage_forms",
        )
        self.app.backend_admin_authorized = True
        self.app.forms = [{"id_pk": 51, "event_fk": 5, "status": "Ready for review"}]
        self.app.form_importing_ids = set()
        self.app.backend_resource_status = {"participants": "ready"}
        self.app.render = Mock()
        self.app.notify = Mock()

    async def test_import_loads_form_data_and_refreshes_participants(self):
        form_record = {
            "id_pk": 51,
            "user_fk": 7,
            "event_fk": 5,
            "data": {"name": "A", "email": "B", "phone": "C"},
            "drive_url": "https://docs.google.com/spreadsheets/d/private-sheet",
        }
        with (
            patch("application.API_BASE_URL", "https://api.example"),
            patch("application.request_json", new=AsyncMock(return_value=form_record)) as request,
            patch("application.asyncio.to_thread", new=AsyncMock(return_value=[object()])) as run_import,
            patch.object(self.app, "_fetch_backend_event_data", new=AsyncMock()) as refresh,
        ):
            result = await self.app.create_participants_from_form(51)

        self.assertTrue(result)
        self.assertEqual(request.await_args.args, (
            "GET",
            "https://api.example/forms/51",
        ))
        form = run_import.await_args.args[0].__self__
        self.assertEqual(form.id_pk, 51)
        self.assertEqual(form.event_fk, 5)
        self.assertEqual(form.data, form_record["data"])
        self.assertEqual(form.drive_url, form_record["drive_url"])
        refresh.assert_awaited_once_with("participants")
        self.app.notify.assert_called_once()
        self.assertEqual(self.app.form_importing_ids, set())

    async def test_import_rejects_a_form_from_another_event(self):
        self.app.forms = [{"id_pk": 51, "event_fk": 8, "status": "Ready for review"}]
        with patch("application.request_json", new=AsyncMock()) as request:
            result = await self.app.create_participants_from_form(51)

        self.assertFalse(result)
        request.assert_not_awaited()
        self.app.notify.assert_called_once()


class ManageFormsScreenTests(unittest.IsolatedAsyncioTestCase):
    async def test_copy_email_button_targets_loaded_service_account_email(self):
        email = "forms-service@example.test"
        with patch(
            "views.forms.ft.CopyToClipboard",
            side_effect=lambda value: SimpleNamespace(data=value),
        ) as copy_action:
            screen = manage_forms_screen(
                page=Mock(),
                event={"id": 5, "name": "Test Event"},
                forms=[],
                status="ready",
                service_email=email,
                email_status="ready",
            )
        copy_action.assert_called_once_with(email)

        controls = [screen]
        copy_buttons = []
        while controls:
            control = controls.pop()
            if getattr(control, "content", None) == "Copy email":
                copy_buttons.append(control)
            controls.extend(getattr(control, "controls", []) or [])
            content = getattr(control, "content", None)
            if content is not None and not isinstance(content, str):
                controls.append(content)

        self.assertEqual(len(copy_buttons), 1)
        self.assertFalse(copy_buttons[0].disabled)
        self.assertEqual(copy_buttons[0].action.data, email)

    async def test_each_form_button_calls_import_for_its_form(self):
        on_import = AsyncMock()
        screen = manage_forms_screen(
            page=Mock(),
            event={"id": 5, "name": "Test Event"},
            forms=[
                {"id_pk": 51, "event_fk": 5, "status": "Ready for review"},
                {"id_pk": 52, "event_fk": 5, "status": "Ready for review"},
            ],
            status="ready",
            on_import=on_import,
        )

        controls = [screen]
        buttons = []
        while controls:
            control = controls.pop()
            if getattr(control, "content", None) == "Create Participants":
                buttons.append(control)
            controls.extend(getattr(control, "controls", []) or [])
            content = getattr(control, "content", None)
            if content is not None and not isinstance(content, str):
                controls.append(content)

        self.assertEqual(len(buttons), 2)
        for button in buttons:
            await button.on_click(None)

        self.assertEqual(
            [call.args[0] for call in on_import.await_args_list],
            [52, 51],
        )


if __name__ == "__main__":
    unittest.main()
