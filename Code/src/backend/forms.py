"""
======================General descriptions======================
Creation Date: 2/nov/2026
File: forms.py
Created by: Eduardo J. Matos
Contributers:
    * Eduardo J. Matos
    *
-----------------------------------------------------------------
Description:
This script will be used to handle the forms data and send it to the backend.
======================Modification Info==========================
Last modification date: 7/dic/2026
Last modified by: Eduardo J. Matos
-----------------------------------------------------------------
Last modifications:
    * Create operations require a JSON record containing the generated ID.
    * Participant imports reject unexpected lookup statuses and invalid response payloads.
    * Workbook downloads are staged in a temporary file, validated, and atomically moved into cache.
    * Invalid cached workbooks are downloaded again; cache paths are anchored beside forms.py.
    * save() returns the backend response.
================================================================
"""
import hashlib
import logging
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from textwrap import dedent
from zipfile import BadZipFile
import requests
from openpyxl import load_workbook
from openpyxl.utils.exceptions import InvalidFileException
from rich.console import Console
from .participant import Participant
from .http_client import request_json

logger = logging.getLogger(__name__)
CACHE_DIR = Path(__file__).resolve().parent / "cache"

"""
data format:
{
    "name": "A", #Letter of the column where the name is located.
    "email": "B", #Letter of the column where the email is located.
    "phone": "C" #Letter of the column where the phone is located.
    .
    .
    .
    Other columns.
}
"""
class Forms():
    _session = requests.Session()
    _console = Console(color_system="truecolor")

    def __init__(self, user_fk, drive_url, data, id_pk=None, event_fk=None):
        self.id_pk = id_pk
        self.user_fk = user_fk
        self.event_fk = event_fk
        self.data = data # json that contains: for example {"name"= "A", "email"="B", "phone"="C"}
        self.drive_url = drive_url
        # self.json = self.to_json()

        self.base_url = os.getenv("API_BASE_URL", "http://localhost:8000").rstrip("/")
        self.url = f"{self.base_url}/forms"

        # self.save()  # Call save method to send data to the backend
        
        # if self.data is None:
        #     self.import_data()  # Import data from the associated Excel file
        
    @classmethod
    def create(cls, **kwargs):
        """
        Creates a Forms instance and immediately saves it to the backend.
        Parameters:
            **kwargs: Keyword arguments to initialize the Forms instance.
        Returns:
            Forms: The created Forms instance.
        """
        form = cls(**kwargs)
        form.save()
        return form

    def _request(self, method, url, **kwargs):
        """
        Sends an HTTP request, logs errors with response details, and returns the 
        parsed JSON.

        Parameters:
            method (str): The HTTP method (GET, POST, PUT, DELETE).
            url (str): The URL to send the request to.
            **kwargs: Additional arguments for the request (e.g., json, params, headers, timeout).

        Returns:
            dict | list | None: The parsed JSON response from the server, or None if the response body is empty.

        Raises:
            requests.exceptions.HTTPError: If the server returns an HTTP error status code.
            requests.exceptions.RequestException: If a connection or request-level error occurs.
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
        Returns a string representation of the Forms instance.
        """
        output = dedent(f"""\
            id_pk: {self.id_pk}
            user_fk: {self.user_fk}
            event_fk: {self.event_fk}
            data: {self.data}
            drive_url: {self.drive_url}""")

        with self._console.capture() as capture:
            self._console.print_json(data=self.to_json())

        return f"{output}\n{capture.get()}"

    def refresh(self):
        if not self.id_pk:
            raise ValueError("Cannot refresh: id_pk is missing.")

        updated_record = self._request("GET", f"{self.url}/{self.id_pk}")
        self.user_fk = updated_record.get("user_fk")
        self.event_fk = updated_record.get("event_fk")
        self.data = updated_record.get("data")
        self.drive_url = updated_record.get("drive_url")

        logger.info("Refresh successful: %s", updated_record)
        return updated_record

    def save(self):
        """
        Saves the form data to the server.
        """
        payload = self.to_json()
        if self.id_pk is None:
            updated_record = self._request("POST", self.url, json=payload)
            if not isinstance(updated_record, dict) or updated_record.get("id_pk") is None:
                raise RuntimeError(
                    "The backend did not return a created form record with an ID. "
                    "The create request may have succeeded; reconcile it before retrying."
                )
            self.id_pk = updated_record["id_pk"]
        else:
            updated_record = self._request("PUT", f"{self.url}/{self.id_pk}", json=payload)

        logger.info("Save successful for form ID %s", self.id_pk)
        return updated_record

    async def save_async(self):
        """Save the form without blocking the async UI event loop."""
        payload = self.to_json()
        if self.id_pk is None:
            updated_record = await request_json("POST", self.url, json=payload)
            if not isinstance(updated_record, dict) or updated_record.get("id_pk") is None:
                raise RuntimeError(
                    "The backend did not return a created form record with an ID. "
                    "The create request may have succeeded; reconcile it before retrying."
                )
            self.id_pk = updated_record["id_pk"]
        else:
            updated_record = await request_json(
                "PUT",
                f"{self.url}/{self.id_pk}",
                json=payload,
            )
            if updated_record is None:
                updated_record = self.to_json()

        logger.info("Save successful for form ID %s", self.id_pk)
        return updated_record

    def delete(self):
        """
        This method deletes the Forms from the backend.
        """
        if not self.id_pk:
            raise ValueError("Cannot delete: id_pk is missing.")

        self._request("DELETE", f"{self.url}/{self.id_pk}")
        self.id_pk = None
        logger.info("Delete successful.")

    def get_app_email(self) -> str | None:
        """
        Retrieves the application email from the backend.

        :return: The email that accesses Google Drive data, or None if unavailable.
        """
        data = self._request("GET", f"{self.base_url.rstrip('/')}/app-email")
        if isinstance(data, dict):
            return data.get("app_email")
        return None
    def to_json(self):
        """
        This function will be used to create a JSON object from the form data.
        :return: JSON object
        """
        form_json = {
            "id_pk": self.id_pk,
            "user_fk": self.user_fk,
            "event_fk": self.event_fk,
            "data": self.data,
            "drive_url": self.drive_url
        }
        return form_json

    def create_participant(self):
        """
        Creates or updates participants from the Excel file for this form's event.
        Returns:
            list: A list of Participant instances created or updated.
        """
        if self.event_fk is None:
            logger.warning("Cannot create participants: event_fk is missing.")
            return []

        table = self.get_all_rows()
        participants = []

        for row in table:
            params = {
                "name": row.get(self.data.get("name")),
                "email": row.get(self.data.get("email")),
                "event_fk": self.event_fk,
            } # event_fk is used to filter participants for the specific event.
            response = self._session.get(
                f"{self.base_url}/participants/email_name_search", params=params, timeout=120
            )

            if response.status_code == 200: # If participant already exists, update it.
                logger.info("Participant found for form %s; updating record", self.id_pk)
                record = response.json()
                if not isinstance(record, dict):
                    raise ValueError(
                        "Participant lookup returned an invalid response format."
                    )
                # if phone is not None:
                #     if isinstance(phone, float) and phone.is_integer():
                #         phone = int(phone)
                #     phone = str(phone).strip()
                participant = Participant.create(
                    name=record.get("name"),
                    email=record.get("email"),
                    phone=record.get("phone"),
                    user_fk=record.get("user_fk"),
                    room_fk=record.get("room_fk"),
                    checkin=record.get("checkin"),
                    checkout=record.get("checkout"),
                    extra_info=record.get("extra_info"),
                    id_pk=record.get("id_pk"),
                    event_fk=self.event_fk,
                )
                participants.append(participant)
                # participant.save()  # Save the updated participant
            elif response.status_code == 404:
                logger.info("Creating participant from form %s", self.id_pk)
                phone = row.get(self.data.get("phone"))
                if phone is not None:
                    if isinstance(phone, float) and phone.is_integer():
                        phone = int(phone)
                    phone = str(phone).strip()
                participant = Participant.create(
                    name=row.get(self.data.get("name")),
                    email=row.get(self.data.get("email")),
                    phone=phone,
                    event_fk=self.event_fk,
                )
                participants.append(participant)
            else:
                response.raise_for_status()
                raise RuntimeError(
                    "Unexpected HTTP status code "
                    f"{response.status_code} during participant lookup."
                )

        return participants

    # def get_app_email(self):
    #     """
    #     This function will be used to get the email of the app from the backend.
    #     :return: email of the app.
    #     """
    #     try:
    #         response = requests.get(f"{self.url}/app-email", timeout=120)
    #         response.raise_for_status()  # Raise an exception for HTTP errors
    #         app_email = response.json().get("email")
    #         return app_email
    #     except requests.exceptions.HTTPError as err:
    #         print(f"HTTP Error: {err}")
    #         print("Details:", response.json())
    #         return None
    #     except requests.exceptions.RequestException as err:
    #         print(f"Connection Error: {err}")
    #         return None

    # def _load_workbook(self):
    #     """
    #     Loads the cached Excel workbook, downloading it first if missing.
    #     Raises:
    #         ValueError: If id_pk is missing.
    #     Returns:
    #         openpyxl.workbook.workbook.Workbook: The loaded workbook.
    #     """
    #     if not self.id_pk:
    #         raise ValueError("Cannot load workbook: id_pk is missing.")

    #     path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"
    #     try:
    #         if self.cache_up_to_date():
    #             logger.info("Using cached workbook at %s", path)
    #             return load_workbook(path, data_only=True)
    #         pass
    #     except FileNotFoundError:
    #         pass
    #     except (BadZipFile, InvalidFileException) as err:
    #         logger.warning("Cached workbook is invalid and will be downloaded again: %s", err)

    #     self.download_excel_from_middleman(save_path=path)
    #     return load_workbook(path, data_only=True)

    def get_by_name(self, name):
        """
        Retrieves a row from the Excel file based on the name.
        Args:
            name (str): The name to search for in the Excel file.
        Returns:
            dict: A dictionary representing the row data if found, else None.
        """
        wb = self._load_workbook()
        try:
            sheet = wb.active
            for row in sheet.iter_rows(min_row=2):
                row_data = {cell.column_letter: cell.value for cell in row}
                if row_data.get(self.data["name"]) == name:
                    return row_data
            return None
        finally:
            wb.close()

    def get_by_email(self, email):
        """
        Retrieves a row from the Excel file based on the email.
        Args:
            email (str): The email to search for in the Excel file.
        Returns:
            dict: A dictionary representing the row data if found, else None.
        """
        wb = self._load_workbook()
        try:
            sheet = wb.active
            for row in sheet.iter_rows(min_row=2):
                row_data = {cell.column_letter: cell.value for cell in row}
                if row_data.get(self.data["email"]) == email:
                    return row_data
            return None
        finally:
            wb.close()

    def get_all_rows(self):
        """
        Retrieves all rows from the Excel file as a list of dictionaries.
        Returns:
            list: A list of dictionaries, each representing a row in the Excel file.
        """
        wb = self._load_workbook()
        try:
            sheet = wb.active
            return [
                {cell.column_letter: cell.value for cell in row}
                for row in sheet.iter_rows(min_row=2)
            ]
        finally:
            wb.close()

    # def import_data(self):
    #     """
    #     This function will be used to import data from the asociated excel file and save 
    #     it to the backend's cache.
    #     :return: None
    #     """
        
    #     # TODO: Implement the logic to read the Excel file and import data into self.data
    #     self.download_excel_from_middleman()
    #     wb = load_workbook(f"cache/forms_{self.id_pk}.xlsx", data_only=True)
    #     sheet = wb.active
    #     for row in sheet.iter_rows(min_row=2, max_row=10, min_col=1, max_col=3, values_only=True):
    #         print(row)

    #     wb.close()

    def _version_path(self, workbook_path):
        return Path(workbook_path).with_suffix(".version")

    def _get_remote_version_token(self):
        """
        Fetches the lightweight version token for the Drive file from the middleman.
        """
        metadata = self._request(
            "POST",
            f"{self.base_url}/excel-metadata",
            json={"link": self.drive_url},
        )
        if not isinstance(metadata, dict) or not metadata.get("version_token"):
            raise RuntimeError(
                "Middleman /excel-metadata response did not include a valid version_token."
            )
        return str(metadata["version_token"])

    def _load_workbook(self):
        """
        Loads the cached Excel workbook, downloading it first if missing, stale, or invalid.
        Raises:
            ValueError: If id_pk is missing.
        Returns:
            openpyxl.workbook.workbook.Workbook: The loaded workbook.
        """
        if not self.id_pk:
            raise ValueError("Cannot load workbook: id_pk is missing.")

        path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"
        version_path = self._version_path(path)
        remote_token = self._get_remote_version_token()

        try:
            if path.is_file() and version_path.is_file():
                cached_token = version_path.read_text(encoding="utf-8").strip()
                if cached_token == remote_token:
                    logger.info("Using cached workbook at %s", path)
                    return load_workbook(path, data_only=True)
        except (BadZipFile, InvalidFileException) as err:
            logger.warning(
                "Cached workbook is invalid and will be downloaded again: %s", err
            )
            version_path.unlink(missing_ok=True)

        self.download_excel_from_middleman(save_path=path, version_token=remote_token)
        return load_workbook(path, data_only=True)

    def download_excel_from_middleman(self, save_path=None, version_token=None):
        """
        Downloads the Excel file from the middleman service, validates it,
        atomically moves it into place, and records its version token.
        Args:
            save_path (str | Path | None): The path where the downloaded file will be saved.
            version_token (str | None): Optional pre-fetched version token to save alongside the cache.
        Raises:
            ValueError: If id_pk is missing and save_path is not provided.
            requests.exceptions.RequestException: If there's an error during the file download.
        """
        if save_path is None:
            if not self.id_pk:
                raise ValueError("Cannot determine cache filename: id_pk is missing.")
            save_path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"

        save_path = Path(save_path)
        save_path.parent.mkdir(parents=True, exist_ok=True)

        middleman_url = f"{self.base_url}/download-excel"
        payload = {"link": self.drive_url}
        temporary_path = None
        response_token = None

        try:
            with self._session.post(
                middleman_url, json=payload, stream=True, timeout=120
            ) as response:
                response.raise_for_status()
                response_token = response.headers.get("X-Excel-Version")

                with NamedTemporaryFile(
                    mode="wb",
                    dir=save_path.parent,
                    prefix=f".{save_path.stem}.",
                    suffix=save_path.suffix,
                    delete=False,
                ) as file:
                    temporary_path = Path(file.name)
                    for chunk in response.iter_content(chunk_size=8192):
                        if chunk:
                            file.write(chunk)

            workbook = load_workbook(temporary_path, data_only=True, read_only=True)
            workbook.close()
            os.replace(temporary_path, save_path)
            temporary_path = None

            token_to_save = response_token or version_token or self._get_remote_version_token()
            self._version_path(save_path).write_text(token_to_save, encoding="utf-8")

            logger.info("File successfully downloaded and saved to %s", save_path)
        except requests.exceptions.RequestException as err:
            logger.error("Failed to download the file from %s: %s", middleman_url, err)
            raise
        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    logger.warning(
                        "Could not remove temporary workbook file %s",
                        temporary_path,
                        exc_info=True,
                    )

    def cache_up_to_date(self):
        """
        Compare the locally saved version token against the middleman's current token.

        Returns:
            bool: False if the cache or version file is missing, or if the tokens differ.
        """
        if not self.id_pk:
            return False

        cache_path = CACHE_DIR / f"forms_{self.id_pk}.xlsx"
        version_path = self._version_path(cache_path)
        if not cache_path.is_file() or not version_path.is_file():
            return False

        cached_token = version_path.read_text(encoding="utf-8").strip()
        return cached_token == self._get_remote_version_token()