"""Event-scoped administrator landing screen."""

import flet as ft

from views.components import BLUE, MUTED, NAVY, TEXT, card, heading, pill


SECTIONS = [
    ("participants", "Participants", ft.Icons.GROUPS, "Roster and room assignments"),
    ("manage_areas", "Areas", ft.Icons.MAP_OUTLINED, "Locations for rooms and activities"),
    ("manage_rooms", "Rooms", ft.Icons.HOTEL, "Room inventory and availability"),
    ("manage_activities", "Activities", ft.Icons.EVENT_NOTE, "Sessions attached to this event"),
    ("manage_attendance", "Attendance", ft.Icons.FACT_CHECK, "Check-in and check-out records"),
    ("manage_forms", "Manage Forms", ft.Icons.DYNAMIC_FORM, "Registration sheet and import setup"),
    ("reports", "Reports & Statistics", ft.Icons.QUERY_STATS, "Attendance and event summaries"),
]


def event_dashboard(event, navigate, on_back):
    """Show the selected event context before opening any event-specific data."""
    details = []
    if event.get("date"):
        date_text = str(event["date"])
        if event.get("end_date") and event["end_date"] != event["date"]:
            date_text += f" – {event['end_date']}"
        details.append(ft.Row(spacing=8, controls=[
            ft.Icon(ft.Icons.CALENDAR_TODAY, size=17, color=BLUE),
            ft.Text(date_text, size=14, color=MUTED),
        ]))
    if event.get("time"):
        details.append(ft.Row(spacing=8, controls=[
            ft.Icon(ft.Icons.SCHEDULE, size=17, color=BLUE),
            ft.Text(str(event["time"]), size=14, color=MUTED),
        ]))
    if event.get("location"):
        details.append(ft.Row(spacing=8, controls=[
            ft.Icon(ft.Icons.LOCATION_ON, size=17, color=BLUE),
            ft.Text(str(event["location"]), size=14, color=MUTED),
        ]))

    section_cards = []
    for route, title, icon, subtitle in SECTIONS:
        section_cards.append(ft.Container(
            width=285,
            on_click=lambda e, target=route: navigate(target),
            content=card(ft.Row(spacing=13, controls=[
                ft.Container(width=42, height=42, alignment=ft.Alignment.CENTER,
                    bgcolor=ft.Colors.BLUE_50, border_radius=12,
                    content=ft.Icon(icon, size=22, color=BLUE)),
                ft.Column(expand=True, tight=True, spacing=4, controls=[
                    ft.Text(title, size=16, weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text(subtitle, size=12, color=MUTED),
                ]),
                ft.Icon(ft.Icons.CHEVRON_RIGHT, color=MUTED),
            ]), padding=17),
        ))

    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16, controls=[
        heading("Event Dashboard", "All sections below are scoped to this event", ft.OutlinedButton(
            content="Back to Admin Dashboard", icon=ft.Icons.ARROW_BACK, on_click=lambda: on_back(),
        )),
        card(ft.Column(tight=True, spacing=12, controls=[
            ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Text(event.get("name") or "Unnamed Event", size=21,
                        weight=ft.FontWeight.BOLD, color=NAVY),
                pill(f"Event ID: {event.get('id')}", color=BLUE),
            ]),
            *details,
        ])),
        ft.Text("Event operations", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
        ft.Row(wrap=True, spacing=12, run_spacing=12, controls=section_cards),
    ])
