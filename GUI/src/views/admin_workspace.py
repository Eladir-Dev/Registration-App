"""Administrator dashboard and in-memory operational management screens."""

import flet as ft
from views.components import BLUE, GREEN, MUTED, NAVY, TEXT, card, heading, pill


def admin_dashboard(events, participants, rooms, announcements, attendance, navigate):
    checked = sum(bool(value) for value in attendance.values())
    stats = [
        ("Participants", len(participants), ft.Icons.GROUPS, BLUE),
        ("Upcoming events", len(events), ft.Icons.CALENDAR_MONTH, ft.Colors.PURPLE_700),
        ("Available rooms", sum(room["available"] for room in rooms), ft.Icons.HOTEL, GREEN),
        ("Checked in", checked, ft.Icons.CHECK_CIRCLE_OUTLINE, ft.Colors.ORANGE_700),
    ]
    cards = [ft.Container(width=225, content=card(ft.Row(spacing=12, controls=[
        ft.Icon(icon, size=24, color=color),
        ft.Column(tight=True, spacing=3, controls=[ft.Text(str(value), size=24, weight=ft.FontWeight.BOLD, color=TEXT), ft.Text(label, size=12, color=MUTED)]),
    ]))) for label, value, icon, color in stats]
    shortcuts = [
        ("Manage Participants", "participants", ft.Icons.GROUPS),
        ("Manage Events", "manage_events", ft.Icons.CALENDAR_MONTH),
        ("Manage Rooms", "manage_rooms", ft.Icons.HOTEL),
        ("Announcements", "manage_announcements", ft.Icons.CAMPAIGN),
        ("Attendance", "manage_attendance", ft.Icons.FACT_CHECK),
        ("Reports & Statistics", "reports", ft.Icons.QUERY_STATS),
    ]
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=20, controls=[
        heading("Admin Dashboard", "Event operations overview"),
        ft.Row(wrap=True, spacing=14, run_spacing=14, controls=cards),
        card(ft.Column(tight=True, spacing=14, controls=[
            ft.Text("Operations", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
            ft.Row(wrap=True, spacing=10, run_spacing=10, controls=[
                ft.OutlinedButton(content=label, icon=icon, on_click=lambda e, target=target: navigate(target))
                for label, target, icon in shortcuts
            ]),
        ])),
        card(ft.Column(tight=True, spacing=8, controls=[
            ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.NOTIFICATIONS_NONE, color=BLUE), ft.Text("Latest announcement", size=17, weight=ft.FontWeight.BOLD, color=TEXT)]),
            ft.Text(announcements[0]["title"] if announcements else "No announcements published", size=15, color=NAVY),
            ft.Text(announcements[0]["summary"] if announcements else "Create an announcement to inform participants.", size=13, color=MUTED),
        ])),
    ])


def _record_dialog(page, title, fields, on_save, record=None):
    """Fields are (key, label, optional choices); all records stay in memory."""
    editing = record is not None
    inputs = {}
    controls = []
    for key, label, choices in fields:
        current = record.get(key, "") if editing else ""
        if key == "available" and editing:
            current = "Available" if current else "Assigned"
        if choices:
            field = ft.Dropdown(label=label, value=current or choices[0], expand=True,
                                options=[ft.DropdownOption(text=choice) for choice in choices])
        else:
            field = ft.TextField(label=label, value=str(current), expand=True)
        inputs[key] = field
        controls.append(field)
    error = ft.Text("", size=13, color=ft.Colors.RED_700)

    def save():
        values = {key: control.value for key, control in inputs.items()}
        if any(not str(value or "").strip() for value in values.values()):
            error.value = "Complete all required fields."
            error.update()
            return
        if "available" in values:
            values["available"] = values.pop("available") == "Available"
        if "capacity" in values:
            try:
                values["capacity"] = int(values["capacity"])
                if values["capacity"] < 1:
                    raise ValueError
            except ValueError:
                error.value = "Capacity must be a positive whole number."
                error.update()
                return
        if editing:
            values["id"] = record["id"]
        on_save(values)
        page.pop_dialog()

    page.show_dialog(ft.AlertDialog(
        modal=True, title=ft.Text(title),
        content=ft.Column(tight=True, spacing=10, controls=[*controls, error]),
        actions=[ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
                 ft.Button(content="Save", icon=ft.Icons.SAVE, on_click=save)],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def _delete_confirmation(page, title, description, on_delete):
    def remove():
        on_delete()
        page.pop_dialog()
    page.show_dialog(ft.AlertDialog(
        modal=True, title=ft.Text(title), content=ft.Text(description),
        actions=[ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
                 ft.Button(content="Delete", icon=ft.Icons.DELETE_OUTLINE, bgcolor=ft.Colors.RED_700,
                           color=ft.Colors.WHITE, on_click=remove)],
    ))


def _manager_screen(title, subtitle, rows, label_fn, fields, page, on_save, on_delete, add_label="Add"):
    cards = []
    for row in rows:
        cards.append(card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, vertical_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[
                ft.Column(expand=True, tight=True, spacing=4, controls=[
                    ft.Text(label_fn(row)[0], size=16, weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text(label_fn(row)[1], size=13, color=MUTED),
                ]),
                ft.Row(tight=True, spacing=0, controls=[
                    ft.IconButton(icon=ft.Icons.EDIT_OUTLINED, tooltip="Edit", icon_color=BLUE,
                                  on_click=lambda e, item=row: _record_dialog(page, f"Edit {title.rstrip('s')}", fields, on_save, item)),
                    ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Delete", icon_color=ft.Colors.RED_700,
                        on_click=lambda e, item=row: _delete_confirmation(page, "Delete this item?", label_fn(item)[0], lambda: on_delete(item))),
                ]),
            ])))
    add_button = ft.Button(content=add_label, icon=ft.Icons.ADD,
        on_click=lambda: _record_dialog(page, add_label, fields, on_save))
    header = (
        ft.Column(tight=True, spacing=8, controls=[heading(title, subtitle),
            ft.Row(alignment=ft.MainAxisAlignment.END, controls=[add_button])])
        if page.width and page.width < 640 else heading(title, subtitle, add_button)
    )
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14, controls=[
        header,
        *(cards or [card(ft.Text("Nothing here yet. Use the button above to add the first item.", color=MUTED))]),
    ])


def manage_events_screen(events, page, on_save, on_delete):
    fields = [("name", "Event name", None), ("date", "Date", None), ("time", "Time", None),
              ("location", "Location", None), ("description", "Description", None),
              ("category", "Category", ["Conference", "Workshop", "Networking", "Other"])]
    return _manager_screen("Manage Events", "Create and update the event schedule", events,
        lambda x: (x["name"], f'{x["date"]} · {x["time"]} · {x["location"]}'), fields, page, on_save, on_delete, "Add Event")


def manage_rooms_screen(rooms, page, on_save, on_delete):
    fields = [("room", "Room number", None), ("building", "Building", None), ("capacity", "Capacity", None),
              ("available", "Availability", ["Available", "Assigned"])]
    return _manager_screen("Manage Rooms", "Track room inventory and availability", rooms,
        lambda x: (x["room"], f'{x["building"]} · Capacity {x["capacity"]} · {"Available" if x["available"] else "Assigned"}'),
        fields, page, on_save, on_delete, "Add Room")


def manage_announcements_screen(announcements, page, on_save, on_delete):
    fields = [("title", "Title", None), ("date", "Publish date", None), ("summary", "Short description", None),
              ("body", "Announcement details", None), ("tag", "Category", ["Important", "Travel", "Planning", "General"])]
    return _manager_screen("Manage Announcements", "Publish information for participants", announcements,
        lambda x: (x["title"], f'{x["date"]} · {x["tag"]} · {x["summary"]}'), fields, page, on_save, on_delete, "Publish")


def manage_attendance_screen(participants, attendance, on_toggle):
    rows = []
    for person in participants:
        checked = attendance.get(person["email"].lower(), False)
        rows.append(card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.Column(expand=True, tight=True, spacing=3, controls=[
                ft.Text(person["name"], weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(f'{person["event"]} · {person["email"]}', size=12, color=MUTED),
            ]),
            ft.Row(tight=True, spacing=8, controls=[pill("Checked in" if checked else "Not checked in", color=GREEN if checked else MUTED),
                ft.OutlinedButton(content="Check out" if checked else "Check in", on_click=lambda e, p=person: on_toggle(p))]),
        ])))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12, controls=[
        heading("Manage Attendance", "Monitor participant check-ins and check-outs"),
        *(rows or [card(ft.Text("No participants are registered yet.", color=MUTED))]),
    ])


def reports_screen(participants, events, rooms, announcements, attendance):
    checked = sum(bool(attendance.get(person["email"].lower(), False)) for person in participants)
    stats = [("Participants", len(participants)), ("Events", len(events)),
             ("Rooms available", sum(bool(room["available"]) for room in rooms)),
             ("Checked in", checked), ("Attendance rate", f"{round(checked * 100 / len(participants)) if participants else 0}%"),
             ("Announcements", len(announcements))]
    tiles = [ft.Container(width=220, content=card(ft.Column(tight=True, spacing=5, controls=[
        ft.Text(str(value), size=26, weight=ft.FontWeight.BOLD, color=NAVY), ft.Text(label, size=13, color=MUTED),
    ]))) for label, value in stats]
    attendance_rows = []
    for person in participants:
        checked_in = attendance.get(person["email"].lower(), False)
        attendance_rows.append(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.Text(person["name"], color=TEXT),
            pill("Checked in" if checked_in else "Not checked in", color=GREEN if checked_in else MUTED),
        ]))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=18, controls=[
        heading("Reports & Statistics", "Live summary from this session's event data"),
        ft.Row(wrap=True, spacing=14, run_spacing=14, controls=tiles),
        card(ft.Column(tight=True, spacing=10, controls=[
            ft.Text("Attendance by participant", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
            *attendance_rows,
        ])),
    ])
