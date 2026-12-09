import unittest
from unittest.mock import AsyncMock, patch

from backend.event_queries import create_event, fetch_events


class EventQueryTests(unittest.IsolatedAsyncioTestCase):
    async def test_fetch_events_returns_only_events_owned_by_user(self):
        records = [
            {
                "id_pk": 1,
                "user_fk": 7,
                "name": "Owned event",
                "start_time": "2026-12-10T09:00:00+00:00",
            },
            {
                "id_pk": 2,
                "user_fk": 8,
                "name": "Other user's event",
                "start_time": "2026-12-10T10:00:00+00:00",
            },
        ]
        with patch("backend.event_queries.request_json", new=AsyncMock(return_value=records)):
            events = await fetch_events(7)

        self.assertEqual([event["id"] for event in events], [1])

    async def test_fetch_events_requires_a_user_id(self):
        with patch("backend.event_queries.request_json", new=AsyncMock()) as request:
            with self.assertRaises(ValueError):
                await fetch_events(None)

        request.assert_not_awaited()

    async def test_create_event_sends_owner_id_to_backend(self):
        response = {"id_pk": 3, "user_fk": 7}
        with patch("backend.event_queries.request_json", new=AsyncMock(return_value=response)) as request:
            created = await create_event(
                user_fk=7,
                name="My event",
                start_time="2026-12-11T09:00:00+00:00",
                end_time=None,
                created_date="2026-12-09T00:00:00+00:00",
                location="Main hall",
            )

        self.assertEqual(created["id_pk"], 3)
        self.assertEqual(request.await_args.kwargs["json"]["user_fk"], 7)


if __name__ == "__main__":
    unittest.main()
