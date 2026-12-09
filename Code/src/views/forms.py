"""Event-scoped Manage Forms screen with local-only draft creation."""

import re
import flet as ft

from views.components import BLUE, MUTED, NAVY, card, heading, local_data_notice, pill


def _create_draft_dialog(page, event, on_create):
    sheet_url = ft.TextField(label="Google Sheet URL", hint_text="Paste the sheet URL", keyboard_type=ft.KeyboardType.URL)
    name_column = ft.TextField(label="Name column (required)", hint_text="Column letter, e.g. B")
    email_column = ft.TextField(label="Email column (required)", hint_text="Column letter, e.g. C")
    phone_column = ft.TextField(label="Phone column (optional)", hint_text="Column letter, e.g. D")
    error = ft.Text("", size=13, color=ft.Colors.RED_700)

    def save_draft():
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
        if on_create(url, mapping) is False:
            return
        page.pop_dialog()

    page.show_dialog(ft.AlertDialog(
        modal=True,
        title=ft.Text("Create Form Draft"),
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
            ft.Button(content="Save local draft", icon=ft.Icons.SAVE, on_click=save_draft),
        ],
        actions_alignment=ft.MainAxisAlignment.END,
    ))


def manage_forms_screen(
    page, event, forms, local_drafts, *, status="blocked", error=None, on_retry=None,
    service_email=None, email_status="idle", email_error=None, on_retry_email=None, on_create=None,
):
    """Never retrieve registration PII or write live forms using local-only auth."""
    controls = [heading("Manage Forms", "Registration sheet setup for this event", ft.Button(
        content="Create Form", icon=ft.Icons.ADD,
        on_click=lambda: _create_draft_dialog(page, event, on_create),
    ))]
    controls.append(card(ft.Column(tight=True, spacing=10, controls=[
        ft.Text("Google service account", size=16, weight=ft.FontWeight.BOLD, color=NAVY),
        ft.Text("Grant this email access to the Google Sheet so the backend can read its registration rows.",
                size=13, color=MUTED),
        ft.Row(wrap=True, spacing=10, controls=[
            ft.Text(service_email or ("Loading service account email…" if email_status == "loading"
                else "Service account email unavailable"), size=14, color=BLUE),
            ft.ProgressRing(width=18, height=18, visible=email_status == "loading"),
            ft.TextButton(content="Retry", icon=ft.Icons.REFRESH, on_click=on_retry_email,
                          visible=email_status == "error"),
        ]),
        ft.Text(email_error or "", size=12, color=ft.Colors.RED_700, visible=email_status == "error"),
    ])))
    controls.append(local_data_notice("Form setup"))

    if local_drafts:
        controls.append(ft.Text("Local drafts · not sent to the backend", size=17,
                                weight=ft.FontWeight.BOLD, color=NAVY))
        for draft in local_drafts:
            controls.append(card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Column(tight=True, spacing=4, controls=[
                    ft.Text(f"Draft {draft['local_id']}", size=15, weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text(f"Event ID: {draft.get('event_fk')} · {draft.get('mapping_summary')}", size=13, color=MUTED),
                ]),
                pill("Local draft", color=BLUE),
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
        for form in forms:
            controls.append(card(ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Column(tight=True, spacing=4, controls=[
                    ft.Text(f"Form #{form.get('id_pk')}", weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text(f"Event ID: {form.get('event_fk')}", size=13, color=MUTED),
                ]),
                pill(form.get("status") or "Status unavailable"),
            ])))
    controls.append(card(ft.Text(
        "Live creation and participant importing are disabled until the Render API verifies administrator permissions. "
        "Saving here creates only an in-memory draft; it does not call Forms.create() or create_participant().",
        size=13, color=MUTED,
    )))
    return ft.Column(expand=True, scroll=ft.ScrollMode.AUTO, spacing=14, controls=controls)
