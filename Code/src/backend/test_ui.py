"""Console test menu for backend records; deliberately separate from the Flet GUI."""

import asyncio
from getpass import getpass
from pathlib import Path
import re
import sys

import httpx2 as httpx
import requests

if __package__ in (None, ""):
    source_root = str(Path(__file__).resolve().parents[1])
    if source_root not in sys.path:
        sys.path.insert(0, source_root)

from backend import API_BASE_URL
from backend.forms import Forms
from backend.user import User


async def test_ui():
    """Run the command-line backend test menu without opening the GUI."""
    menu_str = """
    ======================Test UI Menu======================
    1. Get all users
    2. Get all forms
    3. Create a test form object
    4. Create an administrator user
    0. Exit
    ========================================================
    >>> """
    while True:
        choice = input(menu_str)
        try:
            if choice == "1":
                await get_users()
            elif choice == "2":
                await get_forms()
            elif choice == "3":
                test_form = create_test_form()
                print("Prepared test form (not saved):")
                print(test_form)
            elif choice == "4":
                create_admin_user()
            elif choice == "0":
                print("Exiting the test UI.")
                break
            else:
                print("Invalid choice. Please try again.")
        except (
            httpx.HTTPError,
            requests.exceptions.RequestException,
            RuntimeError,
            ValueError,
        ) as error:
            print(f"Backend request failed: {error}")


def create_admin_user():
    """Create an administrator on the configured backend after confirmation."""
    username = input("Username: ").strip()
    name = input("Full name: ").strip()
    email = input("Email: ").strip()
    password = getpass("Password: ")
    confirm_password = getpass("Confirm password: ")

    if not username or not name or not email or not password:
        raise ValueError("Username, name, email, and password are required.")
    if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
        raise ValueError("Enter a valid email address.")
    if len(password) < 8:
        raise ValueError("Password must be at least 8 characters.")
    if password != confirm_password:
        raise ValueError("The passwords do not match.")

    print(f"Target API: {API_BASE_URL}")
    if input('Type "CREATE" to create this administrator: ').strip() != "CREATE":
        print("Administrator creation cancelled.")
        return None

    user = User.create(
        username=username,
        name=name,
        email=email,
        password=password,
        role="Admin",
    )
    print(f"Administrator created successfully (ID: {user.id_pk}).")
    return user


async def get_users():
    """Fetch the users collection using the endpoint in the supplied test file."""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{API_BASE_URL.rstrip('/')}/users", timeout=120)
            response.raise_for_status()
        users = response.json()
        print("Here are all the users:")
        for user in users:
            print(f"ID: {user['id_pk']} | Username: {user['name']} | Email: {user['email']}")
    except httpx.HTTPError:
        raise


def create_test_form():
    """Create a local test Forms object; this does not save it to the backend."""
    test_data = {
        "name": "B",
        "email": "C",
        "phone": "D",
        "tipo_entrada": "E",
        "alergias": "F",
        "comentarios": "G",
    }
    return Forms(
        user_fk=1,
        drive_url=(
            "https://docs.google.com/spreadsheets/d/"
            "1wm8dO2hlW3gGA5IsAG2jM1Ujq5ELi_NkwiZCDNh77CY/"
            "edit?resourcekey=&gid=1035676178#gid=1035676178"
        ),
        data=test_data,
        event_fk=1,
    )


async def get_forms():
    """Fetch forms and display records as Forms domain objects."""
    async with httpx.AsyncClient() as client:
        response = await client.get(f"{API_BASE_URL.rstrip('/')}/forms", timeout=120)
        response.raise_for_status()
    forms = response.json()
    print("Here are all the forms:")
    for form in forms:
        print(f"ID: {form['id_pk']} | User FK: {form['user_fk']} | Event FK: {form['event_fk']}")
        record = Forms(
            user_fk=form["user_fk"],
            drive_url=form["drive_url"],
            data=form["data"],
            id_pk=form["id_pk"],
            event_fk=form["event_fk"],
        )
        print(record)


if __name__ == "__main__":
    asyncio.run(test_ui())
