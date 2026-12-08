"""Privacy-safe, read-only administrator forms screen."""

import flet as ft

from views.components import BLUE, MUTED, NAVY, card, heading, pill


def manage_forms_screen(forms, *, status="ready", error=None, on_retry=None):
    """Display only sanitized form IDs, event IDs, and processing status."""
    controls = [heading(
        "Manage Forms",
        "Read-only registration form summaries · personal fields are hidden",
        pill("Read only"),
    )]

    if status == "loading":
        controls.append(card(ft.Row(
            alignment=ft.MainAxisAlignment.CENTER,
            spacing=14,
            controls=[ft.ProgressRing(), ft.Text("Loading forms…", size=15, color=MUTED)],
        )))
    elif status in {"blocked", "error"}:
        controls.append(card(ft.Column(
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=12,
            controls=[
                ft.Icon(ft.Icons.LOCK_OUTLINE, size=28, color=BLUE),
                ft.Text(error or "Forms are not available.", size=14, color=MUTED,
                        text_align=ft.TextAlign.CENTER),
                ft.Button(content="Try again", icon=ft.Icons.REFRESH, on_click=on_retry),
            ],
        )))
    elif not forms:
        controls.append(card(ft.Column(tight=True, spacing=6, controls=[
            ft.Text("No forms are available.", size=16, weight=ft.FontWeight.BOLD, color=NAVY),
            ft.Text("When authorized form access is enabled, records will appear here.",
                    size=13, color=MUTED),
        ])))
    else:
        for form in forms:
            form_id = form.get("id_pk")
            event_id = form.get("event_fk")
            controls.append(card(ft.Column(tight=True, spacing=12, controls=[
                ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                    ft.Text(f"Form #{form_id if form_id is not None else '—'}",
                            size=16, weight=ft.FontWeight.BOLD, color=NAVY),
                    pill(form.get("status") or "Status unavailable"),
                ]),
                ft.Row(spacing=8, controls=[
                    ft.Icon(ft.Icons.CALENDAR_MONTH, size=17, color=BLUE),
                    ft.Text(f"Event ID: {event_id if event_id is not None else '—'}",
                            size=14, color=MUTED),
                ]),
            ])))

    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14, controls=controls)
