"""
======================General descriptions======================
Creation Date: 20/nov/2026
File: activity.py
Created by: Eduardo J. Matos
Contributers:
    * Eduardo J. Matos
-----------------------------------------------------------------
Description:
This script contains the Activity class and its methods to 
interface with the backend application for the activity table.
======================Modification Info==========================
Last modification date: 6/dic/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * All the print statments were changed to us logging.
    * A Create method was created for Activity.
        - This method creates an Activity instance and immediately saves it to the backend.
    * A helper method (_request) was created.
        - This method sends an HTTP request, logs errors with response details, 
          and returns JSON.
    * Get and Set methods were created for the description attribute.
    * Save, Refresh, and Delete methods were modified
        - Now they use the _request method for HTTP requests.
    * Added POST response format validation before reading the created record ID.
        - Unexpected response formats are logged as warnings.
================================================================
"""
import logging
import os
from textwrap import dedent
import requests
from rich.console import Console

logger = logging.getLogger(__name__)

class Activity:
    # Class-level session shares the TCP connection pool across all instances
    _session = requests.Session()
    _console = Console(color_system="truecolor")

    def __init__(self, area_fk=None, description=None, id_pk=None):
        """
        Initializes the Activity object and syncs it with the backend.
        
        :param area_fk: ID of the associated area (optional).
        :param description: Description of the activity (optional).
        :param id_pk: Primary key. If None, a new record will be created on save.
        """
        self.id_pk = id_pk
        self.area_fk = area_fk
        self.description = description
        
        # Pulls the base URL from the environment
        base_url = os.getenv("API_BASE_URL", "http://localhost:8000")
        # Endpoint URL mapped to the FastAPI backend route
        self.url = f"{base_url}/activities"
        
        # self.json = self.to_json()
        # self.save()
    
    @classmethod
    def create(cls, **kwargs):
        """
        Creates an Activity instance and immediately saves it to the backend.
        Parameters:
            **kwargs: Keyword arguments for the Activity constructor.
        Returns:
            Activity: The newly created Activity instance.
        """
        activity = cls(**kwargs)
        activity.save()
        return activity

    def _request(self, method, url, **kwargs):
        """
        Sends an HTTP request, logs errors with response details, and returns JSON.
        Parameters:
            method (str): The HTTP method (GET, POST, PUT, DELETE).
            url (str): The URL to send the request to.
            **kwargs: Additional arguments for the request (e.g., headers, data).
        Returns:
            dict: The JSON response from the server or an error message.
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
            logger.error("HTTP Error on %s %s: %s | Details: %s", method, url, err, details)
            raise
        except requests.exceptions.RequestException as err:
            logger.error("Connection Error on %s %s: %s", method, url, err)
            raise

    def __str__(self):
        """
        Provides a formatted string and JSON output for the console.
        """
        output = dedent(f"""\
            id_pk: {self.id_pk}
            area_fk: {self.area_fk}
            description: {self.description}""")

        with self._console.capture() as capture:
            self._console.print_json(data=self.to_json())

        return f"{output}\n{capture.get()}"

    def refresh(self):
        """
        Refreshes the Activity instance with the latest data from the backend.
        Raises:
            ValueError: If id_pk is missing.
        Returns:
            dict: The updated activity data.
        """
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")

        updated_record = self._request("GET", f"{self.url}/{self.id_pk}")
        self.area_fk = updated_record.get("area_fk")
        self.description = updated_record.get("description")

        logger.info("Refresh successful: %s", updated_record)
        return updated_record

    def save(self):
        """
        Saves the Activity instance to the backend. If id_pk is None, 
        it creates a new record.
        Raises:
            ValueError: If id_pk is missing.
        Returns:
            dict: The updated activity data.
        """
        payload = self.to_json()
        if self.id_pk is None:
            updated_record = self._request("POST", self.url, json=payload)
            if isinstance(updated_record, dict):
                self.id_pk = updated_record.get("id_pk")
            else:
                logger.warning("Unexpected response format: %s", updated_record)
        else:
            updated_record = self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)

        logger.info("Save successful: %s", updated_record)
        return updated_record

    def delete(self):
        """
        Deletes the Activity instance from the backend.
        Raises:
            ValueError: If id_pk is missing.
        """
        if not self.id_pk:
            raise ValueError("Cannot delete: id_pk is missing.")

        self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None
        logger.info("Delete successful.")

    def to_json(self):
        """
        Creates a JSON object representation of the activity data.
        """
        return {
            "id_pk": self.id_pk,
            "area_fk": self.area_fk,
            "description": self.description
        }

    def get_description(self):
        """
        Returns the description of the activity.
        """
        return self.description

    def set_description(self, description):
        """
        Sets the description of the activity.
        """
        self.description = description