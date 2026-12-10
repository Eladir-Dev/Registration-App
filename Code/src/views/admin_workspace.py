"""Administrator dashboard and in-memory operational management screens."""

import datetime
import inspect
import flet as ft
from views.components import BLUE, GREEN, MUTED, NAVY, TEXT, card, heading, local_data_notice, pill


def admin_dashboard(events, announcements, on_open_event, *, status="ready", error=None, on_retry=None):
    """Admin landing page: upcoming selectable backend events and latest notices."""
    controls = [heading("Admin Dashboard", "Upcoming events and the latest announcements")]
    if status == "loading":
        controls.append(card(ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=12, controls=[
            ft.ProgressRing(), ft.Text("Loading events…", color=MUTED),
        ])))
    elif status == "error":
        controls.append(card(ft.Column(tight=True, spacing=10, controls=[
            ft.Text(error or "Unable to load events from the server.", color=MUTED),
            ft.Button(content="Try again", icon=ft.Icons.REFRESH, on_click=on_retry),
        ])))
    else:
        today = datetime.date.today()
        upcoming = []
        for event in events:
            try:
                event_date = datetime.date.fromisoformat(str(event.get("date") or ""))
            except ValueError:
                continue
            if event_date >= today:
                upcoming.append(event)
        event_cards = []
        for event in upcoming:
            details = [ft.Text(str(value), size=13, color=MUTED)
                       for value in (event.get("date"), event.get("time"), event.get("location")) if value]
            event_cards.append(ft.Container(width=310, content=card(ft.Column(tight=True, spacing=10, controls=[
                ft.Text(event.get("name") or "Unnamed Event", size=17, weight=ft.FontWeight.BOLD, color=NAVY),
                *details,
                ft.OutlinedButton(content="Open event dashboard", icon=ft.Icons.ARROW_FORWARD,
                    disabled=event.get("id") is None,
                    on_click=lambda e, item=event: on_open_event(item)),
            ]), padding=17)))
        controls.extend([
            ft.Text("Upcoming events", size=19, weight=ft.FontWeight.BOLD, color=TEXT),
            ft.Row(wrap=True, spacing=14, run_spacing=14, controls=event_cards)
            if event_cards else card(ft.Text("There are no upcoming events with a valid start date.", color=MUTED)),
        ])

    latest = list(announcements or [])[:3]
    announcement_cards = [card(ft.Column(tight=True, spacing=5, controls=[
        ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.NOTIFICATIONS_NONE, color=BLUE),
            ft.Text(item.get("title") or "Announcement", size=16, weight=ft.FontWeight.BOLD, color=NAVY)]),
        ft.Text(item.get("date") or "", size=12, color=MUTED),
        ft.Text(item.get("summary") or "", size=13, color=TEXT),
    ])) for item in latest]
    controls.extend([
        ft.Text("Latest announcements · local test data", size=19, weight=ft.FontWeight.BOLD, color=TEXT),
        *(announcement_cards or [card(ft.Text("No announcements are available.", color=MUTED))]),
    ])
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=16, controls=controls)


def _record_dialog(page, title, fields, on_save, record=None):
    """Fields are (key, label, optional choices, required)."""
    editing = record is not None
    inputs = {}
    required_keys = set()
    controls = []
    for field in fields:
        key, label, choices = field[:3]
        required = field[3] if len(field) > 3 else True
        current = record.get(key, "") if editing else ""
        if required:
            required_keys.add(key)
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

    async def save(e=None):
        values = {key: control.value for key, control in inputs.items()}
        if any(not str(values.get(key) or "").strip() for key in required_keys):
            error.value = "Complete all required fields."
            error.update()
            return
        if "available" in values:
            values["available"] = values.pop("available") == "Available"
        if editing:
            values["id"] = record["id"]
        saved = on_save(values)
        if inspect.isawaitable(saved):
            saved = await saved
        if saved is False:
            return
        page.pop_dialog()

    page.show_dialog(ft.AlertDialog(
        modal=True, title=ft.Text(title),
        content=ft.Column(tight=True, spacing=10, controls=[*controls, error]),
        actions=[ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
                 ft.Button(content="Save", icon=ft.Icons.SAVE, on_click=save)],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def _delete_confirmation(page, title, description, on_delete):
    async def remove(e=None):
        deleted = on_delete()
        if inspect.isawaitable(deleted):
            deleted = await deleted
        if deleted is not False:
            page.pop_dialog()
    page.show_dialog(ft.AlertDialog(
        modal=True, title=ft.Text(title), content=ft.Text(description),
        actions=[ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
                 ft.Button(content="Delete", icon=ft.Icons.DELETE_OUTLINE, bgcolor=ft.Colors.RED_700,
                           color=ft.Colors.WHITE, on_click=remove)],
    ))


def _manager_screen(title, subtitle, rows, label_fn, fields, page, on_save, on_delete,
                    add_label="Add", add_disabled=False, actions_disabled=False):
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
                                  disabled=actions_disabled,
                                  on_click=lambda e, item=row: _record_dialog(page, f"Edit {title.rstrip('s')}", fields, on_save, item)),
                    ft.IconButton(icon=ft.Icons.DELETE_OUTLINE, tooltip="Delete", icon_color=ft.Colors.RED_700,
                        disabled=actions_disabled,
                        on_click=lambda e, item=row: _delete_confirmation(page, "Delete this item?", label_fn(item)[0], lambda: on_delete(item))),
                ]),
            ])))
    add_button = ft.Button(content=add_label, icon=ft.Icons.ADD, disabled=add_disabled,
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


def create_event_dialog(page, on_create, on_created):
    """Collect event details and create an event for the signed-in user."""
    name = ft.TextField(label="Event name")
    location = ft.TextField(label="Location (optional)")
    error = ft.Text("", size=13, color=ft.Colors.RED_700)
    selected = {
        "start_date": None,
        "start_time": None,
        "end_date": None,
        "end_time": None,
    }

    def select_date(field, button, value):
        if isinstance(value, datetime.datetime):
            value = value.date()
        selected[field] = value
        button.content = value.strftime("%b %d, %Y")
        button.update()

    def select_time(field, button, value):
        selected[field] = value
        button.content = value.strftime("%I:%M %p")
        button.update()

    start_date_button = ft.OutlinedButton(
        content="Choose date",
        icon=ft.Icons.CALENDAR_MONTH,
    )
    start_time_button = ft.OutlinedButton(
        content="Choose time",
        icon=ft.Icons.SCHEDULE,
    )
    end_date_button = ft.OutlinedButton(
        content="Choose date",
        icon=ft.Icons.CALENDAR_MONTH,
    )
    end_time_button = ft.OutlinedButton(
        content="Choose time",
        icon=ft.Icons.SCHEDULE,
    )
    start_date_picker = ft.DatePicker(
        modal=True,
        help_text="Select start date",
        on_change=lambda e: select_date("start_date", start_date_button, e.control.value),
    )
    start_time_picker = ft.TimePicker(
        modal=True,
        help_text="Select start time",
        on_change=lambda e: select_time("start_time", start_time_button, e.control.value),
    )
    end_date_picker = ft.DatePicker(
        modal=True,
        help_text="Select end date",
        on_change=lambda e: select_date("end_date", end_date_button, e.control.value),
    )
    end_time_picker = ft.TimePicker(
        modal=True,
        help_text="Select end time",
        on_change=lambda e: select_time("end_time", end_time_button, e.control.value),
    )
    start_date_button.on_click = lambda _: page.show_dialog(start_date_picker)
    start_time_button.on_click = lambda _: page.show_dialog(start_time_picker)
    end_date_button.on_click = lambda _: page.show_dialog(end_date_picker)
    end_time_button.on_click = lambda _: page.show_dialog(end_time_picker)

    async def save(_):
        if selected["start_date"] is None or selected["start_time"] is None:
            error.value = "Choose both a start date and start time."
            error.update()
            return
        has_end_date = selected["end_date"] is not None
        has_end_time = selected["end_time"] is not None
        if has_end_date != has_end_time:
            error.value = "Choose both an end date and end time, or leave both blank."
            error.update()
            return

        start = datetime.datetime.combine(selected["start_date"], selected["start_time"])
        end = (
            datetime.datetime.combine(selected["end_date"], selected["end_time"])
            if has_end_date
            else None
        )
        message = await on_create(
            name.value or "",
            start.isoformat(timespec="minutes"),
            end.isoformat(timespec="minutes") if end else "",
            location.value or "",
        )
        if message:
            error.value = message
            error.update()
            return
        page.pop_dialog()
        on_created()

    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text("Create event"),
        content=ft.Column(
            tight=True,
            spacing=10,
            controls=[
                name,
                ft.Text("Start date and time"),
                ft.Row(controls=[start_date_button, start_time_button]),
                ft.Text("End date and time (optional)"),
                ft.Row(controls=[end_date_button, end_time_button]),
                location,
                error,
            ],
        ),
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda _: page.pop_dialog()),
            ft.Button(content="Create", icon=ft.Icons.ADD, on_click=save),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def manage_events_screen(
    events,
    *,
    status="ready",
    error=None,
    on_retry=None,
    on_open_event=None,
    page=None,
    on_create_event=None,
    on_event_created=None,
):
    """Show the signed-in user's events and allow creating owned events."""
    create_button = None
    if page is not None and on_create_event is not None and on_event_created is not None:
        create_button = ft.Button(
            content="Create event",
            icon=ft.Icons.ADD,
            on_click=lambda _: create_event_dialog(page, on_create_event, on_event_created),
        )
    controls = [
        heading("My Events", "Events associated with your account", create_button)
    ]
    if status == "loading":
        controls.append(card(ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=14,
            controls=[ft.ProgressRing(), ft.Text("Loading events…", size=15, color=MUTED)])))
    elif status == "error":
        controls.append(card(ft.Column(tight=True, spacing=12, controls=[
            ft.Text(error or "Unable to load events from the server.", size=15, color=MUTED),
            ft.Button(content="Try again", on_click=on_retry),
        ])))
    elif not events:
        controls.append(card(ft.Text("No events are currently available.", size=15, color=MUTED)))
    else:
        for event in events:
            date_parts = [str(value) for value in (event.get("date"), event.get("end_date")) if value]
            if len(date_parts) == 2 and date_parts[0] == date_parts[1]:
                date_parts = date_parts[:1]
            details = []
            if date_parts:
                details.append(ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.CALENDAR_TODAY, size=17, color=BLUE),
                    ft.Text(" – ".join(date_parts), size=14, color=MUTED)]))
            if event.get("time"):
                details.append(ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.SCHEDULE, size=17, color=BLUE),
                    ft.Text(str(event["time"]), size=14, color=MUTED)]))
            if event.get("location"):
                details.append(ft.Row(spacing=8, controls=[ft.Icon(ft.Icons.LOCATION_ON, size=17, color=BLUE),
                    ft.Text(str(event["location"]), size=14, color=MUTED)]))
            controls.append(card(ft.Column(tight=True, spacing=12, controls=[
                ft.Text(event.get("name") or "Unnamed Event", size=17, weight=ft.FontWeight.BOLD, color=NAVY),
                *details,
                ft.OutlinedButton(content="Open event dashboard", icon=ft.Icons.ARROW_FORWARD,
                    disabled=event.get("id") is None or on_open_event is None,
                    on_click=lambda e, item=event: on_open_event(item)),
            ])))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14, controls=controls)


def manage_rooms_screen(rooms, areas, page, on_save, on_delete, status="loading", error=None, on_retry=None):
    area_choices = [area["option"] for area in areas]
    fields = [
        ("room", "Room type", None),
        ("area", "Area", area_choices),
        ("description", "Description", None, False),
    ]
    screen = _manager_screen("Manage Rooms", "Rooms linked to this event", rooms,
        lambda x: (x["room"], f'{x["building"]} · {x["description"] or "No additional description"}'),
        fields, page, on_save, on_delete, "Add Room", add_disabled=status != "ready" or not areas,
        actions_disabled=status != "ready" or not areas)
    if status in {"idle", "loading"}:
        notice = card(ft.Text("Loading rooms from the backend...", color=MUTED))
        screen.controls = [screen.controls[0], notice]
    elif status == "error":
        controls = [ft.Text(error or "Unable to load rooms from the backend.", color=MUTED)]
        if on_retry:
            controls.append(ft.Button(content="Try again", icon=ft.Icons.REFRESH, on_click=on_retry))
        screen.controls = [screen.controls[0], card(ft.Column(tight=True, spacing=10, controls=controls))]
    elif not areas:
        screen.controls = [screen.controls[0], card(ft.Text("No areas are assigned to this event.", color=MUTED))]
    return screen


def manage_areas_screen(areas, page, on_save, on_delete, status="loading", error=None, on_retry=None):
    fields = [
        ("location", "Area name or location", None),
        ("description", "Description (optional)", None, False),
    ]
    screen = _manager_screen(
        "Manage Areas",
        "Areas linked to this event",
        areas,
        lambda area: (
            area["location"],
            area.get("description") or "No additional description",
        ),
        fields,
        page,
        on_save,
        on_delete,
        "Add Area",
        add_disabled=status != "ready",
        actions_disabled=status != "ready",
    )
    if status in {"idle", "loading"}:
        screen.controls = [
            screen.controls[0],
            card(ft.Text("Loading areas from the backend...", color=MUTED)),
        ]
    elif status == "error":
        controls = [ft.Text(error or "Unable to load areas from the backend.", color=MUTED)]
        if on_retry:
            controls.append(ft.Button(
                content="Try again",
                icon=ft.Icons.REFRESH,
                on_click=on_retry,
            ))
        screen.controls = [screen.controls[0], card(ft.Column(tight=True, spacing=10, controls=controls))]
    return screen


def manage_activities_screen(activities, areas, page, on_save, on_delete, selected_event=None,
                             status="loading", error=None, on_retry=None):
    area_choices = [area["option"] for area in areas]
    fields = [
        ("name", "Activity name", None),
        ("description", "Activity description", None, False),
        ("area", "Event area", area_choices),
    ]
    screen = _manager_screen(
        "Manage Activities",
        f"Activities for {selected_event}" if selected_event else "Activities attached to event areas",
        activities,
        lambda item: (
            item["name"],
            f'{item["area"]} · {item.get("description") or "No description"}',
        ),
        fields, page, on_save, on_delete, "Add Activity", add_disabled=status != "ready" or not areas,
        actions_disabled=status != "ready" or not areas,
    )
    if status in {"idle", "loading"}:
        screen.controls = [screen.controls[0], card(ft.Text("Loading activities from the backend...", color=MUTED))]
    elif status == "error":
        controls = [ft.Text(error or "Unable to load activities from the backend.", color=MUTED)]
        if on_retry:
            controls.append(ft.Button(content="Try again", icon=ft.Icons.REFRESH, on_click=on_retry))
        screen.controls = [screen.controls[0], card(ft.Column(tight=True, spacing=10, controls=controls))]
    elif not areas:
        screen.controls = [screen.controls[0], card(ft.Text("No areas are assigned to this event.", color=MUTED))]
    return screen


def manage_announcements_screen(announcements, page, on_save, on_delete):
    fields = [("title", "Title", None), ("date", "Publish date", None), ("summary", "Short description", None),
              ("body", "Announcement details", None), ("tag", "Category", ["Important", "Travel", "Planning", "General"])]
    return _manager_screen("Manage Announcements", "Publish information for participants", announcements,
        lambda x: (x["title"], f'{x["date"]} · {x["tag"]} · {x["summary"]}'), fields, page, on_save, on_delete, "Publish")


def manage_attendance_screen(
    participants,
    on_toggle,
    selected_event=None,
    *,
    status="ready",
    error=None,
    on_retry=None,
):
    search = ft.TextField(hint_text="Search participants by name or email", prefix_icon=ft.Icons.SEARCH, expand=True)
    results = ft.Column(spacing=10)

    def update_results(update_control=True):
        query = (search.value or "").strip().casefold()
        matching = [person for person in participants
                    if query in str(person.get("name") or "").casefold()
                    or query in str(person.get("email") or "").casefold()]
        rows = []
        for person in matching:
            checked = bool(person.get("checkin")) and not bool(person.get("checkout"))
            checked_out = bool(person.get("checkin")) and bool(person.get("checkout"))
            saving = bool(person.get("attendance_saving"))

            async def toggle(e, selected_person=person):
                await on_toggle(selected_person)

            rows.append(card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Column(expand=True, tight=True, spacing=3, controls=[
                    ft.Text(person.get("name") or "Unnamed participant", weight=ft.FontWeight.BOLD, color=TEXT),
                    ft.Text(person.get("email") or "", size=12, color=MUTED),
                ]),
                ft.Row(tight=True, spacing=8, controls=[
                    pill(
                        "Saving" if saving else
                        "Checked in" if checked else
                        "Checked out" if checked_out else
                        "Not checked in",
                        color=GREEN if checked else MUTED,
                    ),
                    ft.OutlinedButton(
                        content=(
                            "Saving..." if saving else
                            "Checked out" if checked_out else
                            "Check out" if checked else
                            "Check in"
                        ),
                        disabled=saving or checked_out,
                        on_click=toggle),
                ]),
            ])))
        results.controls = rows or [card(ft.Text("No matching participants.", color=MUTED))]
        if update_control and results.page is not None:
            results.update()

    search.on_change = lambda e: update_results()
    update_results(update_control=False)
    scope = f" · {selected_event.get('name')}" if selected_event else ""
    controls = [
        heading("Manage Attendance", f"Search and monitor this event's check-ins and check-outs{scope}")
    ]
    if status == "loading":
        controls.append(card(ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=12,
            controls=[ft.ProgressRing(), ft.Text("Loading attendance records...", color=MUTED)],
        )))
    elif status == "error":
        error_controls = [ft.Text(error or "Unable to load attendance records.", color=MUTED)]
        if on_retry:
            error_controls.append(ft.Button(
                content="Try again",
                icon=ft.Icons.REFRESH,
                on_click=on_retry,
            ))
        controls.append(card(ft.Column(tight=True, spacing=10, controls=error_controls)))
    else:
        controls.append(card(ft.Column(tight=True, spacing=12, controls=[search, results])))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=12, controls=controls)


def reports_screen(participants, events, rooms, announcements, attendance, selected_event=None):
    checked = sum(bool(attendance.get(str(person.get("email") or "").lower(), False)) for person in participants)
    stats = [("Participants", len(participants)), ("Selected event", len(events)),
             ("Rooms available", sum(bool(room.get("available")) for room in rooms)),
             ("Checked in", checked),
             ("Attendance rate", f"{round(checked * 100 / len(participants)) if participants else 0}%"),
             ("Announcements", len(announcements))]
    tiles = [ft.Container(width=220, content=card(ft.Column(tight=True, spacing=5, controls=[
        ft.Text(str(value), size=26, weight=ft.FontWeight.BOLD, color=NAVY), ft.Text(label, size=13, color=MUTED),
    ]))) for label, value in stats]
    attendance_rows = []
    for person in participants:
        checked_in = attendance.get(str(person.get("email") or "").lower(), False)
        attendance_rows.append(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
            ft.Text(person.get("name") or "Unnamed participant", color=TEXT),
            pill("Checked in" if checked_in else "Not checked in", color=GREEN if checked_in else MUTED),
        ]))
    subtitle = selected_event.get("name") if selected_event else "Event-specific session summary"
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=18, controls=[
        heading("Reports & Statistics", subtitle),
        local_data_notice("Event reports"),
        ft.Row(wrap=True, spacing=14, run_spacing=14, controls=tiles),
        card(ft.Column(tight=True, spacing=10, controls=[
            ft.Text("Attendance by participant", size=18, weight=ft.FontWeight.BOLD, color=TEXT),
            *(attendance_rows or [ft.Text("No participants are assigned to this event.", color=MUTED)]),
        ])),
    ])
