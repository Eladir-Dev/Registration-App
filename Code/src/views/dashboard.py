"""Overview dashboard screen."""

import flet as ft
from views.components import BLUE, GREEN, MUTED, NAVY, PAGE_BG, TEXT, card, heading, pill


def dashboard_screen(events, announcements, navigate, participant_count=0, user_name="Alex", room_name="A-214", checked_in=False):
    upcoming = events[0] if events else None
    stat_cards = [
        ("My events", str(len(events)), ft.Icons.CALENDAR_MONTH, BLUE),
        ("Room assignment", room_name, ft.Icons.HOTEL, ft.Colors.PURPLE_700),
        ("Attendance", "Checked in" if checked_in else "Not checked in", ft.Icons.CHECK_CIRCLE_OUTLINE, GREEN),
        ("My profile", "Account details", ft.Icons.ACCOUNT_CIRCLE, ft.Colors.ORANGE_700),
    ]
    stats = ft.Row(
        wrap=True,
        spacing=14,
        run_spacing=14,
        controls=[
            ft.Container(
                width=225,
                content=card(
                    ft.Row(
                        spacing=14,
                        controls=[
                            ft.Container(
                                content=ft.Icon(icon, color=color, size=23), width=46, height=46,
                                alignment=ft.Alignment.CENTER, bgcolor=ft.Colors.BLUE_50, border_radius=13,
                            ),
                            ft.Column(
                                tight=True,
                                spacing=4,
                                controls=[ft.Text(value, size=19, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(label, size=12, color=MUTED)],
                            ),
                        ],
                    ),
                    padding=18,
                ),
            )
            for label, value, icon, color in stat_cards
        ],
    )

    event_preview = card(
        ft.Column(tight=True, spacing=14, controls=[
            ft.Text("Next on your schedule", size=17, weight=ft.FontWeight.BOLD, color=TEXT),
            *([pill(upcoming.get("category") or "Event"),
               ft.Text(upcoming["name"], size=21, weight=ft.FontWeight.BOLD, color=NAVY),
               ft.Row(spacing=8, controls=[
                   ft.Icon(ft.Icons.CALENDAR_TODAY, size=17, color=BLUE),
                   ft.Text(
                       " · ".join(
                           str(value)
                           for value in (upcoming.get("date"), upcoming.get("time"))
                           if value
                       ) or "Date and time to be announced",
                       size=14,
                       color=MUTED,
                   ),
               ]),
               ft.Row(spacing=8, controls=[
                   ft.Icon(ft.Icons.LOCATION_ON, size=17, color=BLUE),
                   ft.Text(upcoming.get("location") or "Location to be announced", size=14, color=MUTED),
               ])]
              if upcoming else [ft.Text("No events are currently scheduled.", size=14, color=MUTED)]),
            ft.Button(content="View schedule", icon=ft.Icons.ARROW_FORWARD, on_click=lambda: navigate("events")),
        ]),
    )

    announcement = announcements[0] if announcements else None
    announcement_card = card(
        ft.Column(
            tight=True,
            spacing=10,
            controls=[
                ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.CAMPAIGN, color=BLUE, size=20), ft.Text("Latest announcement", size=17, weight=ft.FontWeight.BOLD, color=TEXT)]),
                ft.Text(announcement["title"] if announcement else "No announcements yet", size=16, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(announcement["summary"] if announcement else "Event updates will appear here.", size=14, color=MUTED),
                ft.TextButton(content="See all announcements", on_click=lambda: navigate("announcements")),
            ],
        )
    )

    shortcuts = card(
        ft.Column(
            tight=True,
            spacing=14,
            controls=[
                ft.Text("Quick actions", size=17, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Row(
                    wrap=True,
                    spacing=10,
                    run_spacing=10,
                    controls=[
                        ft.OutlinedButton(content="Check in", icon=ft.Icons.CHECK_CIRCLE_OUTLINE, on_click=lambda: navigate("attendance")),
                        ft.OutlinedButton(content="My room", icon=ft.Icons.HOTEL, on_click=lambda: navigate("room")),
                        ft.OutlinedButton(content="Event map", icon=ft.Icons.MAP_OUTLINED, on_click=lambda: navigate("maps")),
                        ft.OutlinedButton(content="My profile", icon=ft.Icons.ACCOUNT_CIRCLE, on_click=lambda: navigate("profile")),
                    ],
                ),
            ],
        )
    )

    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=22,
        controls=[
            heading(f"Good morning, {user_name.split()[0]}", "Your event workspace at a glance"),
            stats,
            ft.Row(wrap=True, spacing=18, run_spacing=18, controls=[ft.Container(width=460, content=event_preview), ft.Container(width=460, content=announcement_card)]),
            shortcuts,
        ],
    )
