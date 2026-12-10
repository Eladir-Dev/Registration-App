# TriTerminal

- **University:** University of Puerto Rico at Bayamón (UPRB)
- **Department:** Computer Science
- **Course:** SICI-4430-VH1 — Information Systems Project Management
- **Semester:** C61

TriTerminal is an event registration and operations application. It includes spaces for participants and administrators, with local demo data and read-only API integration for retrieving events.

## Features

### Participants

- Create an account and sign in.
- Browse events, details, and announcements.
- Record attendance and view lodging information.
- View venue information and update their profile.

### Administration

- View the operations dashboard and session reports.
- Manage participants, areas, rooms, activities, and announcements.
- Record participant attendance.
- Browse events available through the API.

## Technology and structure

- **Language:** Python 3.12 or later.
- **Interface:** Flet.
- **Dependencies:** Flet, httpx2, requests, openpyxl, and rich.
- **Data:** Participants, areas, rooms, activities, and forms are retrieved from and saved through the API; announcements and attendance remain in memory for the duration of the session.

```text
Registration-App/
├── run_main.py
├── requirements.txt
├── Code/
│   ├── pyproject.toml
│   └── src/
│       ├── main.py
│       ├── application.py
│       ├── application_navigation.py
│       ├── app_state.py
│       ├── auth_service.py
│       ├── data.py
│       ├── backend/
│       ├── views/
│       └── assets/
└── Documentation/
    ├── Diagrams/
    └── Latex_files/
```

`run_main.py` launches the application from `Code/src`. `Code/pyproject.toml` defines the Flet configuration and development dependencies.

## Requirements

- Python 3.12 or later and pip.
- An API available for retrieving events.
- A valid Fernet key for encrypting user credentials.
- To build the Android app: Flet CLI, Java JDK, and Android SDK configured.
- Windows, macOS, or Linux for development.

## Installation and running

From the repository root, install the dependencies in your Python environment:

```bash
python -m pip install -r requirements.txt
python -m pip install flet-cli
```

Before starting the application, set `API_BASE_URL` to the API's base URL. Also set `USER_ENCRYPTION_KEY` to a valid Fernet key. For example:

**Windows PowerShell**

```powershell
$env:API_BASE_URL = "http://localhost:8000"
$env:USER_ENCRYPTION_KEY = "paste-a-valid-fernet-key-here"
python run_main.py
```

**macOS/Linux**

```bash
export API_BASE_URL="http://localhost:8000"
export USER_ENCRYPTION_KEY="paste-a-valid-fernet-key-here"
python run_main.py
```

You can generate a valid key with:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

The application retrieves events using `GET /events` and uses `/participants`, `/area`, `/rooms`, and `/activities` for participant, area, room, and activity records. If a request fails, the screen displays the error and allows you to retry.

## Building the Android app

Install and configure the Java JDK and Android SDK on your machine, in addition to the dependencies listed above. From the repository root, run:

```bash
flet build apk Code/src --module-name main -o artifacts/android-apk
```

Flet builds the application and places the generated APK in `artifacts/android-apk`. The first build may require an Internet connection to download platform components.

## Demo accounts

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@triterminal.test` | `Admin123!` |
| Participant | `participant@triterminal.test` | `User123!` |

New accounts are assigned the participant role. Local authentication and demo credentials are for development only; they do not replace server-side authentication and authorization in production.

## Data and limitations

- Local accounts are saved in Flet preferences. Announcement and attendance changes are kept in memory and are lost when the application closes.
- The current rooms API schema does not include capacity; the activities schema includes only the area and description, not the date or time.
- Events are retrieved from the API, but event management in the interface is read-only.
- Form retrieval, creation, and import are temporarily enabled for test data. Creating a form sends its user ID, event, Google Sheets URL, and column mapping to the API; each form provides an action to create or update its participants.
- Production use requires server-verified authentication and authorization, as well as persistent storage.

## Team

| Team member | Role | Email | GitHub |
|---|---|---|---|
| Eduardo J. Matos Perez | Programmer | [ejmatosperez@gmail.com](mailto:ejmatosperez@gmail.com) | [@Eladir-Dev](https://github.com/Eladir-Dev) |
| Christian Pagan Calder | Team lead | [Christian.pagan9@upr.edu](mailto:Christian.pagan9@upr.edu) | To be confirmed |
| Bryan Rivera Rivera | Systems analyst | [bryanriver420@gmail.com](mailto:bryanriver420@gmail.com) | [@Embher-dev](https://github.com/Embher-dev) |
| Andres Arocho Nunez | Data retriever | [andres.arocho5@upr.edu](mailto:andres.arocho5@upr.edu) | [@StevenUlion](https://github.com/StevenUlion) |

## Documentation

- [System diagrams](Documentation/Diagrams)
- [Development phases](Documentation/Latex_files/Fases_of_work)
- [Versions and features](Documentation/Latex_files/Versiones_y_Funcionalidades)
