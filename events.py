"""
======================General descriptions======================
Creation Date: 4/dic/2026
File: events.py
Created by: Eduardo J. Matos
Contributers:
    * Eduardo J. Matos
-----------------------------------------------------------------
Description:
This script will be used to handle the events data and send it to the backend.
======================Modification Info==========================
Last modification date: 7/dic/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * Create operations require a JSON record containing the generated ID.
    * Invalid or empty create responses raise an error rather than logging a successful save.
================================================================
"""

import datetime
import logging
import os
from textwrap import dedent

import requests
from rich.console import Console

logger = logging.getLogger(__name__)


class Events:
    """
    This class represents an event and provides methods to create, update, delete, 
    and refresh events through a backend API.
    """
    _session = requests.Session()
    _console = Console(color_system="truecolor")

    def __init__(
        self,
        user_fk,
        start_date,
        end_date,
        created_date=None,
        location=None,
        name=None,
        id_pk=None,
    ):
        self.id_pk = id_pk
        self.user_fk = user_fk
        self.start_date = self._format_date(start_date)
        self.end_date = self._format_date(end_date)
        self.created_date = self._format_date(
            created_date if created_date is not None else datetime.datetime.now()
        )
        self.location = location
        self.name = name

        self.base_url = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
        self.url = f"{self.base_url}/events"

    @classmethod
    def create(cls, **kwargs):
        """
        Create an Events instance and immediately save it to the backend.
        
        Parameters:
            cls: The class itself (Events).
            **kwargs: The fields for the event (user_fk, start_date, end_date,
                        created_date, location, name).
        Returns:
            Events: The created Events instance.
        Raises:
            requests.exceptions.RequestException: If the save operation fails.
        """
        event = cls(**kwargs)
        event.save()
        return event

    def _request(self, method, url, **kwargs):
        """
        Send an HTTP request, log failures, and return the parsed JSON.

        Parameters:
            method (str): The HTTP method (GET, POST, PUT, DELETE).
            url (str): The URL to send the request to.
            **kwargs: Additional arguments to pass to requests.request().
        Returns:
            dict: The parsed JSON response from the server.
        Raises:
            requests.exceptions.RequestException: If the request fails.
        """
        kwargs.setdefault("timeout", 120)
        try:
            response = self._session.request(method, url, **kwargs)
            response.raise_for_status()
            return response.json() if response.content else None
        except requests.exceptions.HTTPError as err:
            try:
                details = err.response.json()
            except ValueError:
                details = err.response.text
            logger.error(
                "HTTP Error on %s %s: %s | Details: %s",
                method,
                url,
                err,
                details,
            )
            raise
        except requests.exceptions.RequestException as err:
            logger.error("Connection Error on %s %s: %s", method, url, err)
            raise

    @staticmethod
    def _format_date(value):
        """Convert date and datetime values to ISO date strings."""
        if isinstance(value, datetime.datetime):
            return value.date().isoformat()
        if isinstance(value, datetime.date):
            return value.isoformat()
        return value

    def __str__(self):
        output = dedent(
            f"""\
            id_pk: {self.id_pk}
            user_fk: {self.user_fk}
            start_date: {self.start_date}
            end_date: {self.end_date}
            created_date: {self.created_date}
            location: {self.location}
            name: {self.name}"""
        )

        with self._console.capture() as capture:
            self._console.print_json(data=self.to_json())

        return f"{output}\n{capture.get()}"

    def refresh(self):
        """Update this event with the latest record from the backend."""
        if self.id_pk is None:
            raise ValueError("Cannot refresh: id_pk is missing.")

        updated_record = self._request("GET", f"{self.url}/{self.id_pk}")
        self.user_fk = updated_record.get("user_fk")
        self.start_date = self._format_date(updated_record.get("start_date"))
        self.end_date = self._format_date(updated_record.get("end_date"))
        self.created_date = self._format_date(updated_record.get("created_date"))
        self.location = updated_record.get("location")
        self.name = updated_record.get("name")

        logger.info("Refresh successful: %s", updated_record)
        # return updated_record

    def save(self):
        """Create or update this event in the backend."""
        payload = self.to_json()
        if self.id_pk is None:
            updated_record = self._request("POST", self.url, json=payload)
            if not isinstance(updated_record, dict) or updated_record.get("id_pk") is None:
                raise RuntimeError(
                    "The backend did not return a created event record with an ID. "
                    "The create request may have succeeded; reconcile it before retrying."
                )
            self.id_pk = updated_record["id_pk"]
        else:
            updated_record = self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)

        logger.info("Save successful: %s", updated_record)
        return updated_record

    def delete(self):
        """Delete this event from the backend."""
        if self.id_pk is None:
            raise ValueError("Cannot delete: id_pk is missing.")

        self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None
        logger.info("Delete successful.")

    def to_json(self):
        """Return the event fields as a JSON-serializable dictionary."""
        return {
            "id_pk": self.id_pk,
            "user_fk": self.user_fk,
            "start_date": self.start_date,
            "end_date": self.end_date,
            "created_date": self.created_date,
            "location": self.location,
            "name": self.name,
        }
