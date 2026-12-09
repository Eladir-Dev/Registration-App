"""Participant directory and in-memory CRUD dialogs."""

import re
import flet as ft
from views.components import BLUE, MUTED, NAVY, TEXT, card, heading


def _participants_table(participants, on_edit, on_delete):
    rows = []
    for participant in participants:
        rows.append(
            ft.DataRow(
                cells=[
                    ft.DataCell(ft.Text(participant["name"], weight=ft.FontWeight.W_500, color=TEXT)),
                    ft.DataCell(ft.Text(participant["email"], color=MUTED)),
                    ft.DataCell(ft.Text(participant["event"], color=TEXT)),
                    ft.DataCell(ft.Text(participant["room"], color=TEXT)),
                    ft.DataCell(
                        ft.Row(tight=True, spacing=2, controls=[
                            ft.IconButton(icon=ft.Icons.EDIT_OUTLINED, tooltip="Edit participant", icon_color=BLUE, on_click=lambda e, p=participant: on_edit(p)),
                            ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Delete participant", icon_color=ft.Colors.RED_700, on_click=lambda e, p=participant: on_delete(p)),
                        ])
                    ),
                ]
            )
        )
    if not rows:
        rows.append(ft.DataRow(cells=[ft.DataCell(ft.Text("No matching participants", color=MUTED))] + [ft.DataCell(ft.Text("")) for _ in range(4)]))
    return ft.DataTable(
        columns=[
            ft.DataColumn(label=ft.Text("Name", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text("Email", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text("Event", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text("Room", weight=ft.FontWeight.BOLD)),
            ft.DataColumn(label=ft.Text("Actions", weight=ft.FontWeight.BOLD)),
        ],
        rows=rows,
        column_spacing=22,
        horizontal_margin=14,
        data_row_min_height=58,
        heading_row_height=52,
        border=ft.Border.all(1, ft.Colors.BLUE_GREY_100),
        border_radius=12,
        heading_row_color=ft.Colors.BLUE_GREY_50,
    )


def participants_screen(participants, event_names, on_add, on_edit, on_delete, screen_width=None,
                        status="loading", error=None, on_retry=None):
    search_field = ft.TextField(
        hint_text="Search Participants...",
        prefix_icon=ft.Icons.SEARCH,
        expand=True,
        on_change=lambda e: update_table(),
    )
    table_host = ft.Container()

    def update_table():
        query = (search_field.value or "").strip().lower()
        filtered = [p for p in participants if query in p["name"].lower() or query in p["email"].lower()]
        table_host.content = _participants_table(filtered, on_edit, on_delete)
        table_host.update()

    search_field.on_change = lambda e: update_table()
    table_host.content = _participants_table(participants, on_edit, on_delete)

    add_button = ft.Button(content="Add Participant", icon=ft.Icons.PERSON_ADD_ALT_1,
                           disabled=status != "ready", on_click=lambda: on_add(event_names))
    header = (
        ft.Column(tight=True, spacing=8, controls=[
            heading("Manage Participants", "Add, search, and update event registrants"),
            ft.Row(alignment=ft.MainAxisAlignment.END, controls=[add_button]),
        ])
        if screen_width and screen_width < 640
        else heading("Manage Participants", "Add, search, and update event registrants", add_button)
    )
    controls = [header]
    if status in {"idle", "loading"}:
        controls.append(card(ft.Text("Loading participants from the backend...", color=MUTED)))
    elif status == "error":
        error_controls = [ft.Text(error or "Unable to load participants from the backend.", color=MUTED)]
        if on_retry:
            error_controls.append(ft.Button(content="Try again", icon=ft.Icons.REFRESH, on_click=on_retry))
        controls.append(card(ft.Column(tight=True, spacing=10, controls=error_controls)))
    else:
        controls.append(card(
            ft.Column(tight=True, spacing=14, controls=[
                ft.Row(spacing=10, controls=[search_field, ft.IconButton(icon=ft.Icons.SEARCH, tooltip="Search participants", on_click=update_table)]),
                ft.Row(scroll=ft.ScrollMode.AUTO, controls=[table_host]),
                ft.Text(f"{len(participants)} participants · loaded from the backend", size=12, color=MUTED),
            ])
        ))
    return ft.Column(
        expand=True,
        scroll=ft.ScrollMode.AUTO,
        spacing=18,
        controls=controls,
    )


def participant_dialog(page, event_names, on_save, participant=None, participants=None, rooms=None):
    editing = participant is not None
    name_field = ft.TextField(label="Full name", value=participant["name"] if editing else "", prefix_icon=ft.Icons.PERSON_OUTLINE)
    email_field = ft.TextField(label="Email", value=participant["email"] if editing else "", prefix_icon=ft.Icons.EMAIL_OUTLINED, keyboard_type=ft.KeyboardType.EMAIL)
    event_dropdown = ft.Dropdown(
        label="Event selection",
        value=participant["event"] if editing else (event_names[0] if event_names else None),
        options=[ft.DropdownOption(text=name) for name in event_names],
    )
    room_options = [
        "Unassigned",
        *[room.get("option", room["room"]) for room in (rooms or [])],
    ]
    current_room = (
        participant.get("room_option", participant.get("room", "Unassigned"))
        if editing else "Unassigned"
    )
    if current_room not in room_options:
        room_options.append(current_room)
    room_field = ft.Dropdown(
        label="Room assignment",
        value=current_room,
        leading_icon=ft.Icons.HOTEL,
        options=[ft.DropdownOption(text=room) for room in room_options],
    )
    error = ft.Text("", size=13, color=ft.Colors.RED_700)

    async def save(e=None):
        name = (name_field.value or "").strip()
        email = (email_field.value or "").strip()
        if len(name) < 2:
            error.value = "Enter the participant's full name."
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            error.value = "Enter a valid email address."
        elif not event_dropdown.value:
            error.value = "Select an event."
        elif not (room_field.value or "").strip():
            error.value = "Select a room assignment."
        elif any(
            row["email"].lower() == email.lower() and (not editing or row["id"] != participant["id"])
            for row in (participants or [])
        ):
            error.value = "A participant with this email already exists."
        else:
            saved = await on_save({
                "id": participant["id"] if editing else None,
                "name": name,
                "email": email,
                "event": event_dropdown.value,
                "room": room_field.value.strip(),
            })
            if saved is False:
                return
            page.pop_dialog()
            return
        error.update()

    dialog = ft.AlertDialog(
        modal=True,
        title=ft.Text("Edit Participant" if editing else "Add Participant"),
        content=ft.Column(tight=True, spacing=12, controls=[name_field, email_field, event_dropdown, room_field, error]),
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
            ft.Button(content="Save", icon=ft.Icons.SAVE, on_click=save),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    )
    page.show_dialog(dialog)


def confirm_delete(page, participant, on_confirm):
    async def remove(e=None):
        deleted = await on_confirm(participant)
        if deleted is not False:
            page.pop_dialog()

    page.show_dialog(
        ft.AlertDialog(
            modal=True,
            title=ft.Text("Delete participant?"),
            content=ft.Text(f"Remove {participant['name']} from this event roster? This cannot be undone."),
            actions=[
                ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
                ft.Button(content="Delete", icon=ft.Icons.DELETE_OUTLINE, bgcolor=ft.Colors.RED_700, color=ft.Colors.WHITE, on_click=remove),
            ],
            actions_alignment=ft.MainAxisAlignment.END,
        )
    )
