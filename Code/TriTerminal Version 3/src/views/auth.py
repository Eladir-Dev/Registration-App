"""Welcome, role-specific sign-in, and participant registration screens."""

import re
import flet as ft
from auth_service import ADMIN_EMAIL, ADMIN_PASSWORD
from views.components import NAVY, TEXT, MUTED, card, action_button


def _brand():
    return ft.Row(
        tight=True,
        spacing=12,
        controls=[
            ft.Image(src="triterminal-logo.png", width=48, height=48, fit=ft.BoxFit.COVER, semantics_label="TriTerminal logo"),
            ft.Column(
                tight=True,
                spacing=0,
                controls=[
                    ft.Text("TriTerminal", size=22, weight=ft.FontWeight.BOLD, color=NAVY),
                    ft.Text("EVENT OPERATIONS", size=10, weight=ft.FontWeight.BOLD, color=MUTED),
                ],
            ),
        ],
    )


def welcome_screen(on_admin_login, on_participant_login, on_register, screen_width=None):
    card_width = min(440, max(280, (screen_width or 468) - 28))
    welcome_card = card(
        ft.Column(
            tight=True,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            spacing=11,
            controls=[
                ft.Row(
                    tight=True,
                    spacing=14,
                    vertical_alignment=ft.CrossAxisAlignment.CENTER,
                    controls=[
                        ft.Image(src="triterminal-logo.png", width=64, height=64, fit=ft.BoxFit.COVER, semantics_label="TriTerminal logo"),
                        ft.Column(tight=True, spacing=2, controls=[
                            ft.Text("TriTerminal", size=28, weight=ft.FontWeight.BOLD, color=NAVY),
                            ft.Text("EVENT OPERATIONS", size=10, weight=ft.FontWeight.BOLD, color=MUTED),
                        ]),
                    ],
                ),
                ft.Text(
                    "Everything you need for a smooth event experience.",
                    size=15, color=MUTED, text_align=ft.TextAlign.CENTER,
                ),
                ft.FilledButton(
                    content="Participant Login",
                    icon=ft.Icons.LOGIN,
                    icon_color=ft.Colors.WHITE,
                    color=ft.Colors.WHITE,
                    bgcolor=NAVY,
                    on_click=on_participant_login,
                    style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
                ),
                ft.OutlinedButton(
                    content="Administrator Login",
                    icon=ft.Icons.ADMIN_PANEL_SETTINGS,
                    icon_color=NAVY,
                    on_click=on_admin_login,
                    style=ft.ButtonStyle(color=NAVY, shape=ft.RoundedRectangleBorder(radius=10)),
                ),
                ft.TextButton(
                    content="Register as a participant",
                    icon=ft.Icons.PERSON_ADD,
                    on_click=on_register,
                ),
                ft.Divider(color=ft.Colors.BLUE_GREY_100),
                ft.Column(tight=True, spacing=5, horizontal_alignment=ft.CrossAxisAlignment.CENTER, controls=[
                    ft.Text("DEVELOPMENT ONLY · LOCAL TEST ACCOUNTS", size=11, weight=ft.FontWeight.BOLD, color=MUTED),
                    ft.Text(f"Admin: {ADMIN_EMAIL} / {ADMIN_PASSWORD}", size=11, color=MUTED, text_align=ft.TextAlign.CENTER),
                    ft.Text("Participant: participant@triterminal.test / User123!", size=11, color=MUTED, text_align=ft.TextAlign.CENTER),
                ]),
            ],
        ),
        padding=20 if screen_width and screen_width < 600 else 24,
        width=card_width,
    )
    return ft.Container(expand=True, alignment=ft.Alignment.CENTER, content=welcome_card)


def auth_screen(mode, on_submit, on_back, screen_width=None):
    registering = mode == "register"
    admin_login = mode == "admin_login"
    form_width = min(460, max(280, (screen_width or 492) - 32))
    name_field = ft.TextField(label="Full name", prefix_icon=ft.Icons.PERSON_OUTLINE, visible=registering)
    email_field = ft.TextField(label="Email address", prefix_icon=ft.Icons.EMAIL_OUTLINED, keyboard_type=ft.KeyboardType.EMAIL)
    password_field = ft.TextField(
        label="Password", prefix_icon=ft.Icons.LOCK_OUTLINE, password=True, can_reveal_password=True
    )
    confirm_field = ft.TextField(
        label="Confirm password", prefix_icon=ft.Icons.LOCK_OUTLINE,
        password=True, can_reveal_password=True, visible=registering,
    )
    overnight_field = ft.RadioGroup(
        value="no",
        content=ft.Row(tight=True, spacing=18, controls=[
            ft.Radio(value="yes", label="Yes"),
            ft.Radio(value="no", label="No"),
        ]),
    )
    accommodation_field = ft.TextField(hint_text="Value")
    message = ft.Text("", color=ft.Colors.RED_700, size=13)

    async def submit():
        name = (name_field.value or "").strip()
        email = (email_field.value or "").strip()
        password = password_field.value or ""
        if registering and (not name or not email or not password or not (confirm_field.value or "")):
            message.value = "Please complete all fields."
        elif not registering and (not email or not password):
            message.value = "Please complete all fields."
        elif registering and len(name) < 2:
            message.value = "Enter your full name to continue."
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            message.value = "Enter a valid email address."
        elif len(password) < (8 if registering else 1):
            message.value = "Password must be at least 8 characters." if registering else "Please complete all fields."
        elif registering and password != (confirm_field.value or ""):
            message.value = "The passwords do not match."
        else:
            result = await on_submit(
                name, email, password, overnight_field.value == "yes",
                (accommodation_field.value or "").strip(), confirm_field.value or "",
            )
            if result:
                message.value = result
                message.update()
            return
        message.update()

    fields = [email_field, password_field]
    if registering:
        fields.insert(0, name_field)
        fields.extend([
            confirm_field,
            ft.Column(tight=True, spacing=4, controls=[
                ft.Text("STAYING OVERNIGHT?", size=11, weight=ft.FontWeight.BOLD, color=MUTED),
                overnight_field,
            ]),
            ft.Column(tight=True, spacing=4, controls=[
                ft.Text("SPECIAL ACCOMMODATION (OPTIONAL)", size=11, weight=ft.FontWeight.BOLD, color=MUTED),
                accommodation_field,
            ]),
        ])
    title = "Create participant account" if registering else "Administrator Login" if admin_login else "Participant Login"
    subtitle = "New accounts receive the Participant role." if registering else "Sign in with your account credentials."
    links = []
    if registering:
        links.append(ft.TextButton(content="Already registered? Participant Login", on_click=lambda: on_back("participant_login")))
    elif admin_login:
        pass
    else:
        links.extend([
            ft.TextButton(content="New participant? Register", on_click=lambda: on_back("register")),
            ft.TextButton(content="Administrator Login", icon=ft.Icons.ADMIN_PANEL_SETTINGS, on_click=lambda: on_back("admin_login")),
        ])

    form = card(
        ft.Column(
            tight=True,
            spacing=12,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[
                ft.Text(title, size=24, weight=ft.FontWeight.BOLD, color=TEXT),
                ft.Text(subtitle, size=14, color=MUTED),
                *fields,
                message,
                action_button("Create participant account" if registering else "Log in", ft.Icons.ARROW_FORWARD, submit),
                *links,
                ft.TextButton(content="Back to welcome", icon=ft.Icons.ARROW_BACK, on_click=lambda: on_back("welcome")),
            ],
        ),
        padding=22 if screen_width and screen_width < 600 else 30,
        width=form_width,
    )
    return ft.Container(
        expand=True,
        alignment=ft.Alignment.CENTER,
        content=ft.Column(
            expand=True,
            scroll=ft.ScrollMode.AUTO,
            alignment=ft.MainAxisAlignment.CENTER,
            horizontal_alignment=ft.CrossAxisAlignment.CENTER,
            controls=[_brand(), ft.Container(height=14), form],
        ),
    )
