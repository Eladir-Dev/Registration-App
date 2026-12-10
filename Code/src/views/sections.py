"""Room, attendance, maps, profile, and settings screens."""

import flet as ft
from views.components import BLUE, GREEN, MUTED, NAVY, TEXT, card, heading, label_value, pill


def room_screen(room=None):
    room_number = room["room"] if room else "Unassigned"
    building = room["building"] if room else "Room assignment pending"
    room_status = "Confirmed" if room else "Pending"
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            heading("My Room", "Your accommodation information"),
            card(
                ft.Column(
                    tight=True,
                    spacing=22,
                    controls=[
                        ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                            ft.Text("Assigned accommodation", size=17, weight=ft.FontWeight.BOLD, color=TEXT),
                            pill(room_status, color=GREEN if room else MUTED, background=ft.Colors.GREEN_50 if room else ft.Colors.BLUE_GREY_50),
                        ]),
                        ft.Text(f"Room {room_number}", size=32, weight=ft.FontWeight.BOLD, color=NAVY),
                        ft.Row(wrap=True, spacing=30, run_spacing=20, controls=[
                            label_value("Building", building, ft.Icons.HOTEL),
                            label_value("Stay dates", "November 23 – 26, 2026", ft.Icons.CALENDAR_TODAY),
                            label_value("Room type", "Double occupancy", ft.Icons.BED),
                        ]),
                        ft.Divider(color=ft.Colors.BLUE_GREY_100),
                        ft.Text("Room notes", size=15, weight=ft.FontWeight.BOLD, color=TEXT),
                        ft.Text("Check-in begins at 3:00 PM. Bring a photo ID to the residence desk. Linens and towels are provided.", size=14, color=MUTED),
                    ],
                ),
            ),
            card(ft.Row(spacing=12, controls=[ft.Icon(ft.Icons.INFO_OUTLINE, color=BLUE), ft.Text("For room changes or accommodation support, contact the event desk.", size=14, color=MUTED)])),
        ],
    )


def attendance_screen(participant, participant_status, error, toggle_attendance, retry):
    checkin = participant.get("checkin") if participant else None
    checkout = participant.get("checkout") if participant else None
    checked_in = bool(checkin) and not bool(checkout)
    if participant_status == "loading":
        status = "Loading attendance"
    elif participant_status == "saving":
        status = "Saving attendance"
    elif participant_status == "error":
        status = "Attendance unavailable"
    elif participant is None:
        status = "No participant record"
    elif checked_in:
        status = "Checked in"
    elif checkin and checkout:
        status = "Checked out"
    else:
        status = "Not checked in"
    status_color = GREEN if checked_in else ft.Colors.ORANGE_800
    status_bg = ft.Colors.GREEN_50 if checked_in else ft.Colors.ORANGE_50
    action = (
        "Saving attendance" if participant_status == "saving"
        else "Checked out" if checkout
        else "Check out" if checked_in
        else "Check in"
    )
    icon = ft.Icons.LOGOUT if checked_in else ft.Icons.CHECK_CIRCLE_OUTLINE
    disabled = (
        participant_status != "ready"
        or participant is None
        or bool(checkout)
    )

    async def retry_attendance(_):
        await retry()

    attendance_details = []
    if checkin:
        attendance_details.append(
            ft.Text(f"Check-in date: {checkin}", size=13, color=MUTED)
        )
    if checkout:
        attendance_details.append(
            ft.Text(f"Check-out date: {checkout}", size=13, color=MUTED)
        )
    if error:
        attendance_details.append(ft.Text(error, size=13, color=ft.Colors.RED_700))
        attendance_details.append(ft.TextButton(
            content="Retry",
            on_click=retry_attendance,
        ))
    elif participant_status == "ready" and participant is None:
        attendance_details.append(ft.Text(
            "No participant record is linked to this account. Contact the event administrator.",
            size=13,
            color=MUTED,
            text_align=ft.TextAlign.CENTER,
        ))

    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            heading("Check In / Out", "Your attendance is saved to your participant record"),
            card(
                ft.Column(
                    tight=True,
                    horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=16,
                    controls=[
                        ft.Icon(ft.Icons.FACT_CHECK, size=42, color=BLUE),
                        ft.Text("Regional Leadership Summit", size=21, weight=ft.FontWeight.BOLD, color=NAVY, text_align=ft.TextAlign.CENTER),
                        ft.Text("November 24, 2026 · Harborview Conference Center", size=14, color=MUTED, text_align=ft.TextAlign.CENTER),
                        pill(status, color=status_color, background=status_bg),
                        ft.Button(content=action, icon=icon, on_click=toggle_attendance, disabled=disabled, bgcolor=NAVY, color=ft.Colors.WHITE),
                        *attendance_details,
                    ],
                ),
                padding=30,
            ),
            heading("Recent attendance", "Your event activity"),
            card(ft.Row(spacing=12, controls=[ft.Icon(ft.Icons.CHECK_CIRCLE, color=GREEN), ft.Column(tight=True, controls=[ft.Text("Regional Leadership Summit", weight=ft.FontWeight.BOLD, color=TEXT), ft.Text("Status: " + status, size=13, color=MUTED)])])),
        ],
    )


def maps_screen():
    locations = [
        ("Harborview Conference Center", "Main summit venue · Registration and keynote hall", ft.Icons.MEETING_ROOM),
        ("Harborview Residence", "North Wing · Participant accommodation", ft.Icons.HOTEL),
        ("Terrace Pavilion", "Closing reception · Level 2 terrace", ft.Icons.CELEBRATION),
    ]
    location_cards = [
        card(
            ft.Row(spacing=16, controls=[
                ft.Container(content=ft.Icon(icon, color=BLUE, size=24), width=48, height=48, alignment=ft.Alignment.CENTER, bgcolor=ft.Colors.BLUE_50, border_radius=14),
                ft.Column(tight=True, spacing=5, controls=[ft.Text(name, size=16, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(description, size=13, color=MUTED)]),
            ])
        )
        for name, description, icon in locations
    ]
    map_placeholder = card(
        ft.Container(
            height=230,
            alignment=ft.Alignment.CENTER,
            bgcolor=ft.Colors.BLUE_50,
            border_radius=12,
            content=ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER, spacing=10, controls=[
                ft.Icon(ft.Icons.MAP_OUTLINED, size=42, color=BLUE),
                ft.Text("Coming soon", size=17, weight=ft.FontWeight.BOLD, color=NAVY),
                ft.Text("Interactive event maps and directions will be available here.", size=13, color=MUTED, text_align=ft.TextAlign.CENTER),
            ]),
        )
    )
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16, controls=[heading("Event Maps", "Venue and building information"), map_placeholder, *location_cards])


def profile_screen(profile, registered_events, on_edit, on_settings, on_logout):
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=[
            heading("Profile", "Manage your account and event preferences"),
            card(
                ft.Column(tight=True, spacing=18, controls=[
                    ft.Row(spacing=14, controls=[
                        ft.Container(content=ft.Icon(ft.Icons.PERSON, size=30, color=ft.Colors.WHITE), width=58, height=58, alignment=ft.Alignment.CENTER, bgcolor=NAVY, border_radius=29),
                        ft.Column(tight=True, spacing=3, controls=[ft.Text(profile["name"], size=21, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(profile["email"], size=14, color=MUTED)]),
                    ]),
                    ft.Divider(color=ft.Colors.BLUE_GREY_100),
                    ft.Text("Events linked to your account", size=16, weight=ft.FontWeight.BOLD, color=TEXT),
                    *[ft.Row(spacing=10, controls=[ft.Icon(ft.Icons.EVENT, size=18, color=BLUE), ft.Text(event, size=14, color=TEXT)]) for event in registered_events],
                    ft.Row(wrap=True, spacing=10, controls=[
                        ft.Button(content="Edit profile", icon=ft.Icons.EDIT, on_click=on_edit),
                        ft.OutlinedButton(content="Settings", icon=ft.Icons.SETTINGS, on_click=on_settings),
                        ft.TextButton(content="Log out", icon=ft.Icons.LOGOUT, on_click=on_logout),
                    ]),
                ])
            ),
        ],
    )


def settings_screen(profile, save_settings, go_back):
    dietary = ft.TextField(label="Dietary requirements", value=profile.get("dietary", "None"), prefix_icon=ft.Icons.RESTAURANT)
    phone = ft.TextField(label="Phone number", value=profile.get("phone", ""), prefix_icon=ft.Icons.PHONE)
    notice = ft.Text("", color=GREEN, size=13)

    def save():
        profile["dietary"] = (dietary.value or "").strip() or "None"
        profile["phone"] = (phone.value or "").strip()
        notice.value = "Settings saved for this session."
        notice.update()
        save_settings()

    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=18, controls=[
        ft.TextButton(content="Back to profile", icon=ft.Icons.ARROW_BACK, on_click=go_back),
        heading("Settings", "Update your event preferences"),
        card(ft.Column(tight=True, spacing=16, controls=[dietary, phone, notice, ft.Button(content="Save settings", icon=ft.Icons.SAVE, on_click=save)])),
    ])
