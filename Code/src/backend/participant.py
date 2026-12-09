"""
======================General descriptions======================
Creation Date: 19/nov/2026
File: participant.py
Created by: Eduardo J. Matos
Contributers:
    * Eduardo J. Matos
-----------------------------------------------------------------
Description:
This script contains the participant class and its methods to 
interface with the backend application.
======================Modification Info==========================
Last modification date: 7/dic/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * Participant API URLs use API_BASE_URL, falling back to localhost for development.
    * Date and datetime values are serialized as ISO date strings for JSON.
    * Participant lookup handles not-found responses.
    * Create operations require a JSON record containing the generated ID.
        - Invalid or empty create responses raise an error rather than logging a 
          successful save.
================================================================
"""
import os
from datetime import date, datetime
import requests
from rich.console import Console
import logging
from textwrap import dedent

logger = logging.getLogger(__name__)


class Participant:
    # Class-level session shares the TCP connection pool across all instances
    _session = requests.Session()
    _console = Console(color_system="truecolor")

    def __init__(
        self,
        event_fk,
        name,
        email,
        phone=None,
        user_fk=None,
        room_fk=None,
        checkin=None,
        checkout=None,
        extra_info=None,
        id_pk=None,
    ):
        self.id_pk = id_pk
        self.event_fk = event_fk
        self.user_fk = user_fk
        self.room_fk = room_fk
        self.name = name
        self.email = email
        self.phone = phone
        self.checkin = checkin
        self.checkout = checkout
        self.extra_info = extra_info

        # Pulls the base URL from the environment, defaulting to the Render URL if not found
        base_url = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
        self.url = f"{base_url}/participants"

        # self.json = self.to_json()
        # self.save()

    def _request(self, method, url, **kwargs):
        """
        Sends an HTTP request, logs errors with response details, and returns JSON.
        """
        kwargs.setdefault("timeout", 120)
        try:
            response = self._session.request(method, url, **kwargs)
            response.raise_for_status()
            # Handle 204 No Content (common for DELETE)
            return response.json() if response.content else None
        except requests.exceptions.HTTPError as err:
            try:
                details = err.response.json()
            except ValueError:
                details = err.response.text
            logger.error("HTTP Error on %s %s: %s | Details: %s", method, url, err, details)
            raise
        except requests.exceptions.RequestException as err:
            logger.error("Connection Error on %s %s: %s", method, url, err)
            raise

    @classmethod
    def create(cls, **kwargs):
        """Creates a Participant instance and immediately saves it to the backend."""
        participant = cls(**kwargs)
        participant.save()
        return participant

    @staticmethod
    def _format_date(value):
        """Converts date/datetime objects to YYYY-MM-DD strings for FastAPI."""
        if isinstance(value, datetime):
            return value.date().isoformat()
        if isinstance(value, date):
            return value.isoformat()
        return value

    def __str__(self):
        """
        Returns a string representation of Participant (object).
        """
        # console = Console(color_system="truecolor")

        output = dedent(f"""\
            id_pk: {self.id_pk}
            event_fk: {self.event_fk}
            user_fk: {self.user_fk}
            room_fk: {self.room_fk}
            name: {self.name}
            email: {self.email}
            phone: {self.phone}
            checkin: {self.checkin}
            checkout: {self.checkout}
            extra_info: {self.extra_info}""")

        with self._console.capture() as capture:
            self._console.print_json(data=self.to_json())

        return f"{output}\n{capture.get()}"

    # def refresh(self):
    #     """
    #     Updates the local participant data by fetching the latest record from the backend.
    #     """
    #     if not self.id_pk:
    #         print("Cannot refresh: id_pk is missing.")
    #         return

    #     try:
    #         response = self._session.get(f"{self.url}/{self.id_pk}", timeout=120)
    #         response.raise_for_status()
    #         updated_record = response.json()

    #         self.event_fk = updated_record.get("event_fk")
    #         self.user_fk = updated_record.get("user_fk")
    #         self.room_fk = updated_record.get("room_fk")
    #         self.name = updated_record.get("name")
    #         self.email = updated_record.get("email")
    #         self.phone = updated_record.get("phone")
    #         self.checkin = updated_record.get("checkin")
    #         self.checkout = updated_record.get("checkout")
    #         self.extra_info = updated_record.get("extra_info")

    #         self.json = self.to_json()
    #         print("Refresh successful:", updated_record)

    #     except requests.exceptions.HTTPError as err:
    #         print(f"HTTP Error: {err}")
    #         try:
    #             print("Details:", response.json())
    #         except ValueError:
    #             print("Details:", response.text)
    #     except requests.exceptions.RequestException as err:
    #         print(f"Connection Error: {err}")

    def refresh(self):
        """
        Updates the local participant data by fetching the latest record from the backend.
        """
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")

        updated_record = self._request("GET", f"{self.url}/{self.id_pk}")

        self.event_fk = updated_record.get("event_fk")
        self.user_fk = updated_record.get("user_fk")
        self.room_fk = updated_record.get("room_fk")
        self.name = updated_record.get("name")
        self.email = updated_record.get("email")
        self.phone = updated_record.get("phone")
        self.checkin = updated_record.get("checkin")
        self.checkout = updated_record.get("checkout")
        self.extra_info = updated_record.get("extra_info")

        logger.info("Refresh successful: %s", updated_record)
        return updated_record

    def to_json(self):
        """
        Creates a JSON object representation of the participant data.
        """
        return {
            "id_pk": self.id_pk,
            "event_fk": self.event_fk,
            "user_fk": self.user_fk,
            "room_fk": self.room_fk,
            "name": self.name,
            "email": self.email,
            "phone": self.phone,
            "checkin": self._format_date(self.checkin),
            "checkout": self._format_date(self.checkout),
            "extra_info": self.extra_info,
        }

    def exists(self) -> dict | None:
        """
        This method verifies if the participant has already been created in the data base.
        """
        params = {
            "name": self.name,
            "email": self.email,
            "event_fk": self.event_fk,
        }

        try:
            return self._request("GET", self.url, params=params)
        except requests.exceptions.HTTPError as err:
            if err.response is not None and err.response.status_code == 404:
                return None
            raise

    def save(self):
        payload = self.to_json()
        if self.id_pk is None: # TODO: add the exist function.
            updated_record = self._request("POST", self.url, json=payload)
            if not isinstance(updated_record, dict) or updated_record.get("id_pk") is None:
                raise RuntimeError(
                    "The backend did not return a created participant record with an ID. "
                    "The create request may have succeeded; reconcile it before retrying."
                )
            self.id_pk = updated_record["id_pk"]
        else:
            updated_record = self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)
        logger.info("Save successful for participant ID %s", self.id_pk)
        return updated_record
    # def save(self):
    #     """
    #     Saves the participant's data to the backend. Creates a new record if id_pk is None,
    #     otherwise updates the existing record.
    #     Returns: 
    #     """
    #     self.json = self.to_json()
    #     try:
    #         if self.id_pk is None:
    #             response = self._session.post(self.url, json=self.json, timeout=120)
    #             response.raise_for_status()
    #             updated_record = response.json()
    #             self.id_pk = updated_record.get("id_pk")
    #             self.json = self.to_json()
    #         else:
    #             response = self._session.put(f"{self.url}/{self.id_pk}", json=self.json, timeout=120)
    #             response.raise_for_status()
    #             updated_record = response.json()

    #         print("Update successful:", updated_record)
    #         return True

    #     except requests.exceptions.HTTPError as err:
    #         print(f"HTTP Error: {err}")
    #         try:
    #             print("Details:", response.json())
    #         except ValueError:
    #             print("Details:", response.text)
    #         return False
    #     except requests.exceptions.RequestException as err:
    #         print(f"Connection Error: {err}")
    #         return False

    def add_participant_to_room(self, room_fk):
        """
        Assigns the participant to a specific room by updating the room_fk.
        """
        old_fk = self.room_fk
        self.room_fk = room_fk
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.room_fk = old_fk
            raise

    def add_participant_to_event(self, event_fk):
        """
        Assigns the participant to a specific event by updating the event_fk.
        """
        old_fk = self.event_fk
        self.event_fk = event_fk
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.event_fk = old_fk
            raise

    def remove_participant_from_room(self):
        """
        Removes the participant from their assigned room by setting room_fk to None.
        """
        old_fk = self.room_fk
        self.room_fk = None
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.room_fk = old_fk
            raise

    def remove_participant_from_event(self):
        """
        Removes the participant from their assigned event by setting event_fk to None.
        """
        old_fk = self.event_fk
        self.event_fk = None
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.event_fk = old_fk
            raise

    def mark_checkin(self):
        """
        This method takes care of saving the checkin date for the participant.
        """
        old_checkin = self.checkin
        self.checkin = datetime.now()
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.checkin = old_checkin
            raise

    def mark_checkout(self):
        """
        This method takes car of saving the checkout date for the participant.
        """
        old_checkout = self.checkout
        self.checkout = datetime.now()
        try:
            self.save()
        except requests.exceptions.RequestException:
            self.checkout = old_checkout
            raise

    def delete(self):
        if not self.id_pk:
            raise ValueError("Cannot delete: id_pk is missing.")
        self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None  # Clear local ID so the object can't be deleted/updated again
        logger.info("Delete successful.")
    # def delete(self):
    #     """
    #     Deletes the participant data from the backend.
    #     """
    #     if not self.id_pk:
    #         print("Cannot delete: id_pk is missing.")
    #         return

    #     try:
    #         response = self._session.delete(f"{self.url}/{self.id_pk}", timeout=120)
    #         response.raise_for_status()
    #         print("Delete successful.")
    #     except requests.exceptions.HTTPError as err:
    #         print(f"HTTP Error: {err}")
    #         try:
    #             print("Details:", response.json())
    #         except ValueError:
    #             print("Details:", response.text)
    #     except requests.exceptions.RequestException as err:
    #         print(f"Connection Error: {err}")