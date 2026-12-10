"""Role-specific bottom taskbar, hamburger menu, and shared screen shell."""

import flet as ft
from views.components import BORDER, BLUE, MUTED, NAVY, TEXT

PARTICIPANT_NAV = [
    ("dashboard", "Home", ft.Icons.DASHBOARD), ("events", "Events", ft.Icons.CALENDAR_MONTH),
    ("room", "Room", ft.Icons.HOTEL), ("attendance", "Check-in", ft.Icons.CHECK_CIRCLE_OUTLINE),
    ("announcements", "Updates", ft.Icons.CAMPAIGN), ("maps", "Maps", ft.Icons.MAP_OUTLINED),
    ("profile", "Profile", ft.Icons.ACCOUNT_CIRCLE), ("settings", "Settings", ft.Icons.SETTINGS),
    ("logout", "Logout", ft.Icons.LOGOUT),
]
ADMIN_ROOT_NAV = [
    ("admin_dashboard", "Admin Home", ft.Icons.DASHBOARD),
    ("manage_events", "Events", ft.Icons.CALENDAR_MONTH),
    ("manage_announcements", "Updates", ft.Icons.CAMPAIGN),
    ("admin_settings", "Settings", ft.Icons.SETTINGS),
    ("logout", "Logout", ft.Icons.LOGOUT),
]
ADMIN_EVENT_NAV = [
    ("event_dashboard", "Event Overview", ft.Icons.DASHBOARD),
    ("participants", "Participants", ft.Icons.GROUPS),
    ("manage_areas", "Areas", ft.Icons.MAP_OUTLINED),
    ("manage_rooms", "Rooms", ft.Icons.HOTEL),
    ("manage_activities", "Activities", ft.Icons.EVENT_NOTE),
    ("manage_attendance", "Attendance", ft.Icons.FACT_CHECK),
    ("manage_forms", "Forms", ft.Icons.DYNAMIC_FORM),
    ("reports", "Reports", ft.Icons.QUERY_STATS),
    ("admin_dashboard", "Admin Home", ft.Icons.HOME),
    ("logout", "Logout", ft.Icons.LOGOUT),
]


class NavigationShell:
    def _nav_items(self):
        if self.data.role == "admin":
            return ADMIN_EVENT_NAV if self.data.selected_event else ADMIN_ROOT_NAV
        return PARTICIPANT_NAV

    def _show_navigation_menu(self):
        def choose(destination):
            self.page.pop_dialog()
            self.navigate(destination)
        self.page.show_dialog(ft.AlertDialog(
            modal=True, title=ft.Text("Navigate TriTerminal"),
            content=ft.Column(tight=True, controls=[
                ft.ListTile(title=ft.Text(label), leading=ft.Icon(icon), on_click=lambda e, target=key: choose(target))
                for key, label, icon in self._nav_items()
            ]),
            actions=[ft.TextButton(content="Close", on_click=lambda: self.page.pop_dialog())],
        ))

    def _bottom_navigation(self):
        screen = self.data.screen
        active = {"event_detail": "events", "announcement_detail": "announcements"}.get(screen, screen)
        destinations = []
        for key, label, icon in self._nav_items():
            selected = active == key
            destinations.append(ft.Container(
                width=76, height=54, alignment=ft.Alignment.CENTER,
                padding=ft.Padding.symmetric(horizontal=3, vertical=4),
                bgcolor=ft.Colors.BLUE_50 if selected else ft.Colors.TRANSPARENT,
                border_radius=12, tooltip=label,
                on_click=lambda e, target=key: self.navigate(target),
                content=ft.Column(tight=True, horizontal_alignment=ft.CrossAxisAlignment.CENTER,
                    spacing=2, controls=[ft.Icon(icon, size=18, color=BLUE if selected else MUTED),
                        ft.Text(label, size=9, color=NAVY if selected else MUTED,
                                weight=ft.FontWeight.BOLD if selected else ft.FontWeight.NORMAL)]),
            ))
        return ft.Container(bgcolor=ft.Colors.WHITE,
            padding=ft.Padding.symmetric(horizontal=7, vertical=5),
            border=ft.Border.only(top=ft.BorderSide(width=1, color=BORDER)),
            content=ft.Row(scroll=ft.ScrollMode.AUTO, spacing=4, controls=destinations))

    def render(self):
        self.page.clean()
        if not self.data.current_user:
            self._auth_view()
            self.page.update()
            return
        if not self.data.can_access(self.data.screen):
            self.data.screen = "admin_dashboard" if self.data.role == "admin" else "dashboard"
        screen = self.data.screen
        parent = {"event_detail": "events", "announcement_detail": "announcements"}.get(screen, screen)
        fallback = "Admin Dashboard" if self.data.role == "admin" else "Dashboard"
        title = next((label for key, label, _ in self._nav_items() if key == parent), fallback)
        topbar = ft.Container(padding=ft.Padding.symmetric(horizontal=10, vertical=7), bgcolor=ft.Colors.WHITE,
            border=ft.Border.only(bottom=ft.BorderSide(width=1, color=BORDER)),
            content=ft.Row(alignment=ft.MainAxisAlignment.SPACE_BETWEEN, controls=[
                ft.Row(tight=True, spacing=8, controls=[
                    ft.IconButton(icon=ft.Icons.MENU, tooltip="Open navigation", on_click=lambda: self._show_navigation_menu()),
                    ft.Text(title, size=17, weight=ft.FontWeight.BOLD, color=TEXT),
                ]),
                ft.Row(tight=True, spacing=9, controls=[
                    ft.Icon(ft.Icons.NOTIFICATIONS_NONE, color=MUTED, size=20),
                    ft.Container(content=ft.Text(self.data.profile["name"].split()[0], size=12,
                        weight=ft.FontWeight.W_500, color=TEXT), padding=ft.Padding.symmetric(horizontal=9, vertical=6),
                        bgcolor=ft.Colors.BLUE_GREY_50, border_radius=18),
                ]),
            ]))
        body = ft.Container(expand=True, padding=20, content=ft.Column(expand=True, controls=[self._build_screen()]))
        layout = ft.Column(expand=True, spacing=0,
            horizontal_alignment=ft.CrossAxisAlignment.STRETCH,
            controls=[topbar, body, self._bottom_navigation()])
        self.page.add(ft.SafeArea(expand=True, content=layout))
        self.page.update()
