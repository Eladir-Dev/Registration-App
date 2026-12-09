"""Event-scoped Manage Forms screen with backend form creation."""

import inspect
import re
import flet as ft

from views.components import BLUE, MUTED, NAVY, card, heading, pill


def _create_form_dialog(page, event, on_create):
    sheet_url = ft.TextField(label="Google Sheet URL", hint_text="Paste the sheet URL", keyboard_type=ft.KeyboardType.URL)
    name_column = ft.TextField(label="Name column (required)", hint_text="Column letter, e.g. B")
    email_column = ft.TextField(label="Email column (required)", hint_text="Column letter, e.g. C")
    phone_column = ft.TextField(label="Phone column (optional)", hint_text="Column letter, e.g. D")
    error = ft.Text("", size=13, color=ft.Colors.RED_700)

    async def save_form(e=None):
        url = (sheet_url.value or "").strip()
        if not url or not re.match(r"^https://", url, re.IGNORECASE):
            error.value = "Enter a valid HTTPS Google Sheet URL."
            error.update()
            return
        mapping = {
            "name": (name_column.value or "").strip().upper(),
            "email": (email_column.value or "").strip().upper(),
        }
        if phone_column.value and phone_column.value.strip():
            mapping["phone"] = phone_column.value.strip().upper()
        if not mapping["name"] or not mapping["email"]:
            error.value = "Provide the Name and Email column mappings."
            error.update()
            return
        if any(not re.fullmatch(r"[A-Z]+", value) for value in mapping.values()):
            error.value = "Column mappings must use spreadsheet column letters."
            error.update()
            return
        result = on_create(url, mapping)
        if inspect.isawaitable(result):
            result = await result
        if result is False:
            return
        page.pop_dialog()

    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text("Create Form"),
        content=ft.Column(tight=True, spacing=10, controls=[
            ft.Text(f"For {event.get('name') or 'selected event'} · Event ID {event.get('id')}",
                    size=13, color=MUTED),
            sheet_url,
            name_column,
            email_column,
            phone_column,
            ft.Text("Column values are the sheet's letter labels, matching Forms.data.", size=12, color=MUTED),
            error,
        ]),
        actions=[
            ft.TextButton(content="Cancel", on_click=lambda: page.pop_dialog()),
            ft.Button(content="Save to backend", icon=ft.Icons.SAVE, on_click=save_form),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def manage_forms_screen(
    page, event, forms, *, status="blocked", error=None, on_retry=None,
    service_email=None, email_status="idle", email_error=None, on_retry_email=None, on_create=None,
    on_import=None, importing_form_ids=None,
):
    """Create backend form records and display sanitized form summaries."""
    controls = [heading("Manage Forms", "Registration sheet setup for this event", ft.Button(
        content="Create Form", icon=ft.Icons.ADD,
        on_click=lambda: _create_form_dialog(page, event, on_create),
    ))]
    controls.append(card(ft.Column(tight=True, spacing=10, controls=[
        ft.Text("Google service account", size=16, weight=ft.FontWeight.BOLD, color=NAVY),
        ft.Text("Grant this email access to the Google Sheet so the backend can read its registration rows.",
                size=13, color=MUTED),
        ft.Row(wrap=True, spacing=10, controls=[
            ft.Text(service_email or ("Loading service account email…" if email_status == "loading"
                else "Service account email unavailable"), size=14, color=BLUE),
            ft.Button(
                content="Copy email",
                icon=ft.Icons.COPY,
                tooltip="Copy the service account email to the clipboard",
                action=ft.CopyToClipboard(service_email) if service_email else None,
                disabled=email_status != "ready" or not service_email,
            ),
            ft.ProgressRing(width=18, height=18, visible=email_status == "loading"),
            ft.TextButton(content="Retry", icon=ft.Icons.REFRESH, on_click=on_retry_email,
                          visible=email_status == "error"),
        ]),
        ft.Text(email_error or "", size=12, color=ft.Colors.RED_700, visible=email_status == "error"),
    ])))
    controls.append(ft.Text("Backend forms", size=17, weight=ft.FontWeight.BOLD, color=NAVY))
    if status == "loading":
        controls.append(card(ft.Row(alignment=ft.MainAxisAlignment.CENTER, spacing=12, controls=[
            ft.ProgressRing(), ft.Text("Loading form summaries…", color=MUTED),
        ])))
    elif status in {"blocked", "error"}:
        controls.append(card(ft.Column(tight=True, spacing=10, controls=[
            ft.Icon(ft.Icons.LOCK_OUTLINE, size=25, color=BLUE),
            ft.Text(error or "Live forms are unavailable.", size=13, color=MUTED),
            ft.Button(content="Retry", icon=ft.Icons.REFRESH, on_click=on_retry),
        ])))
    elif not forms:
        controls.append(card(ft.Text("No backend form records are available for this event.", color=MUTED)))
    else:
        importing_form_ids = importing_form_ids or set()
        for form in forms:
            form_id = form.get("id_pk")
            importing = str(form_id) in importing_form_ids

            async def import_participants(e, target_form_id=form_id):
                if on_import is None:
                    return
                result = on_import(target_form_id)
                if inspect.isawaitable(result):
                    await result

            controls.append(card(ft.Row(wrap=True, alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Column(tight=True, spacing=4, controls=[
                    ft.Text(f"Form #{form_id}", weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text(f"Event ID: {form.get('event_fk')}", size=13, color=MUTED),
                ]),
                ft.Row(wrap=True, spacing=8, controls=[
                    pill(form.get("status") or "Status unavailable"),
                    ft.ProgressRing(width=18, height=18, visible=importing),
                    ft.Button(
                        content="Importing…" if importing else "Create Participants",
                        icon=ft.Icons.ADD,
                        disabled=importing or on_import is None,
                        on_click=import_participants,
                    ),
                ]),
            ])))
    controls.append(card(ft.Text(
        "Creating a form saves its Google Sheet URL and column mapping to the backend. "
        "Use each form's button to create or update its event participants.",
        size=13, color=MUTED,
    )))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14, controls=controls)
