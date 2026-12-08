"""Event and announcement browsing screens."""

import flet as ft
from views.components import BLUE, MUTED, NAVY, TEXT, card, heading, label_value, pill


def _date_range(item):
    dates = [str(value) for value in (item.get("date"), item.get("end_date")) if value]
    if len(dates) == 2 and dates[0] == dates[1]:
        return dates[0]
    return " – ".join(dates)


def _time_range(item):
    value = item.get("time")
    return str(value) if value else None


def events_screen(events, open_event, *, status="ready", error=None, on_retry=None):
    controls = [heading("Schedule / Events", "Browse your registered event schedule")]

    if status == "loading":
        controls.append(
            card(
                ft.Row(
                    alignment=ft.MainAxisAlignment.CENTER,
                    spacing=14,
                    controls=[ft.ProgressRing(), ft.Text("Loading events…", size=15, color=MUTED)],
                )
            )
        )
    elif status == "error":
        controls.append(
            card(
                ft.Column(
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=12,
                    controls=[
                        ft.Text(error or "Unable to load events from the server.", size=15, color=MUTED),
                        ft.Button(content="Try again", on_click=on_retry),
                    ],
                )
            )
        )
    elif not events:
        controls.append(card(ft.Text("No events are currently available.", size=15, color=MUTED)))
    else:
        for item in events:
            metadata_rows = []
            date_range = _date_range(item)
            if date_range:
                metadata_rows.append(
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.CALENDAR_TODAY, size=17, color=BLUE),
                            ft.Text(date_range, size=14, color=MUTED),
                        ],
                    )
                )
            time_range = _time_range(item)
            if time_range:
                metadata_rows.append(
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.SCHEDULE, size=17, color=BLUE),
                            ft.Text(time_range, size=14, color=MUTED),
                        ],
                    )
                )
            if item.get("location"):
                metadata_rows.append(
                    ft.Row(
                        spacing=8,
                        controls=[
                            ft.Icon(ft.Icons.LOCATION_ON, size=17, color=BLUE),
                            ft.Text(str(item["location"]), size=14, color=MUTED),
                        ],
                    )
                )
            event_content = [
                ft.Row(
                    alignment=ft.MainAxisAlignment.END,
                    controls=[ft.Icon(ft.Icons.EVENT, color=BLUE)],
                ),
                ft.Text(item["name"], size=19, weight=ft.FontWeight.BOLD, color=NAVY),
                *metadata_rows,
                ft.Row(
                    controls=[
                        ft.Button(
                            content="View details",
                            icon=ft.Icons.ARROW_FORWARD,
                            on_click=lambda e, selected=item: open_event(selected),
                        )
                    ]
                ),
            ]
            controls.append(card(ft.Column(tight=True, spacing=13, controls=event_content)))

    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=16,
        controls=controls,
    )


def event_detail_screen(item, go_back):
    details = []
    date_range = _date_range(item)
    if date_range:
        details.append(label_value("Dates", date_range, ft.Icons.CALENDAR_TODAY))
    time_range = _time_range(item)
    if time_range:
        details.append(label_value("Time", time_range, ft.Icons.SCHEDULE))
    if item.get("location"):
        details.append(label_value("Location", str(item["location"]), ft.Icons.LOCATION_ON))
    if not details:
        details.append(ft.Text("No additional event information is available.", size=15, color=MUTED))

    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            ft.TextButton(content="Back to schedule", icon=ft.Icons.ARROW_BACK, on_click=go_back),
            heading(item["name"], "Event details"),
            card(ft.Column(tight=True, spacing=22, controls=details)),
        ],
    )


def announcements_screen(announcements, open_announcement):
    items = []
    for announcement in announcements:
        items.append(
            card(
                ft.Column(
                    tight=True,
                    spacing=12,
                    controls=[
                        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[pill(announcement["tag"]), ft.Text(announcement["date"], size=13, color=MUTED)]),
                        ft.Text(announcement["title"], size=18, weight=ft.FontWeight.BOLD, color=NAVY),
                        ft.Text(announcement["summary"], size=14, color=MUTED),
                        ft.Row(controls=[ft.TextButton(content="View details", icon=ft.Icons.ARROW_FORWARD, on_click=lambda e, selected=announcement: open_announcement(selected))]),
                    ],
                )
            )
        )
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=16,
        controls=[heading("Announcements", "Updates and helpful information from the event team"), *items],
    )


def announcement_detail_screen(item, go_back):
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            ft.TextButton(content="Back to announcements", icon=ft.Icons.ARROW_BACK, on_click=go_back),
            heading(item["title"], item["date"]),
            card(ft.Column(tight=True, spacing=16, controls=[pill(item["tag"]), ft.Text(item["body"], size=16, color=TEXT)])),
        ],
    )
