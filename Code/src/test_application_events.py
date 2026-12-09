import datetime
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from application import TriTerminalApp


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


if __name__ == "__main__":
    unittest.main()
