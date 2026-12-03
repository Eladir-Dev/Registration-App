"""Event and announcement browsing screens."""

import flet as ft
from views.components import BLUE, MUTED, NAVY, TEXT, card, heading, label_value, pill


def events_screen(events, open_event):
    event_cards = []
    for item in events:
        event_cards.append(
            card(
                ft.Column(
                    tight=True,
                    spacing=13,
                    controls=[
                        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[pill(item["category"]), ft.Icon(ft.Icons.EVENT, color=BLUE)]),
                        ft.Text(item["name"], size=19, weight=ft.FontWeight.BOLD, color=NAVY),
                        ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.CALENDAR_TODAY, size=17, color=BLUE), ft.Text(f'{item["date"]} · {item["time"]}', size=14, color=MUTED)]),
                        ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.LOCATION_ON, size=17, color=BLUE), ft.Text(item["location"], size=14, color=MUTED)]),
                        ft.Text(item["description"], size=14, color=MUTED),
                        ft.Row(controls=[ft.Button(content="View details", icon=ft.Icons.ARROW_FORWARD, on_click=lambda e, selected=item: open_event(selected))]),
                    ],
                )
            )
        )
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=16,
        controls=[heading("Schedule / Events", "Browse your registered event schedule"), *event_cards],
    )


def event_detail_screen(item, go_back):
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            ft.TextButton(content="Back to schedule", icon=ft.Icons.ARROW_BACK, on_click=go_back),
            heading(item["name"], "Event details"),
            card(
                ft.Column(
                    tight=True,
                    spacing=22,
                    controls=[
                        pill(item["category"]),
                        ft.Text(item["description"], size=16, color=TEXT),
                        ft.Row(wrap=True, spacing=28, run_spacing=16, controls=[
                            label_value("Date and time", f'{item["date"]} · {item["time"]}', ft.Icons.CALENDAR_TODAY),
                            label_value("Location", item["location"], ft.Icons.LOCATION_ON),
                        ]),
                        ft.Divider(color=ft.Colors.BLUE_GREY_100),
                        ft.Text("Your registration is confirmed. Check the event map for arrival and building information.", size=14, color=MUTED),
                    ],
                ),
            ),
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
