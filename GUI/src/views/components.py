"""Small visual building blocks shared across TriTerminal screens."""

import flet as ft

NAVY = ft.Colors.BLUE_900
BLUE = ft.Colors.BLUE_700
PALE_BLUE = ft.Colors.BLUE_50
SURFACE = ft.Colors.WHITE
PAGE_BG = ft.Colors.BLUE_GREY_50
TEXT = ft.Colors.BLUE_GREY_900
MUTED = ft.Colors.BLUE_GREY_600
BORDER = ft.Colors.BLUE_GREY_100
GREEN = ft.Colors.GREEN_700


def card(content, *, padding=22, bgcolor=SURFACE, width=None):
    return ft.Container(
        content=content,
        padding=padding,
        width=width,
        bgcolor=bgcolor,
        border=ft.Border.all(1, BORDER),
        border_radius=16,
    )


def heading(title, subtitle=None, trailing=None):
    heading_items = [
        ft.Column(
            tight=True,
            spacing=5,
            controls=[
                ft.Text(title, size=28, weight=ft.FontWeight.BOLD, color=TEXT),
                *([ft.Text(subtitle, size=14, color=MUTED)] if subtitle else []),
            ],
        )
    ]
    if trailing:
        heading_items.append(trailing)
    return ft.Row(
        alignment=ft.MainAxisAlignment.SPACE_BETWEEN,
        vertical_alignment=ft.CrossAxisAlignment.CENTER,
        controls=heading_items,
    )


def label_value(label, value, icon=None):
    return ft.Row(
        spacing=12,
        vertical_alignment=ft.CrossAxisAlignment.START,
        controls=[
            ft.Icon(icon, size=19, color=BLUE) if icon else ft.Container(width=19),
            ft.Column(
                tight=True,
                spacing=4,
                controls=[
                    ft.Text(label.upper(), size=11, weight=ft.FontWeight.BOLD, color=MUTED),
                    ft.Text(value, size=15, color=TEXT),
                ],
            ),
        ],
    )


def pill(text, *, color=BLUE, background=PALE_BLUE):
    return ft.Container(
        content=ft.Text(text, size=12, weight=ft.FontWeight.BOLD, color=color),
        padding=ft.Padding.symmetric(horizontal=11, vertical=6),
        bgcolor=background,
        border_radius=20,
    )


def action_button(text, icon, on_click):
    return ft.Button(
        content=text,
        icon=icon,
        on_click=on_click,
        bgcolor=NAVY,
        color=ft.Colors.WHITE,
        style=ft.ButtonStyle(shape=ft.RoundedRectangleBorder(radius=10)),
    )


def text_button(text, on_click, icon=None):
    return ft.TextButton(content=text, icon=icon, on_click=on_click)
