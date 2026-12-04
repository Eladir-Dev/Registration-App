# TriTerminal / Registration-App

**Universidad de Puerto Rico en Bayamon (UPRB)**  
**Departamento de Ciencias de Computos**  
**Curso:** SICI-4430-VH1 Gerencia de Proyectos de Sistemas de Informacion  
**Semestre:** C61

TriTerminal is an event registration and operations application developed as a class project. It provides participant and administrator workspaces for managing events, registrations, attendance, accommodations, announcements, and operational reports.

The current implementation is a Flet UI prototype. Authentication, application records, and changes made during a session are stored in memory and reset when the application is restarted.

## Features

### Participant workspace

- Register a participant account or sign in with a demo account.
- View the event schedule and event details.
- Read announcements and updates.
- Check in or check out for an event.
- View room and accommodation information.
- Review venue locations and event-map information.
- Manage profile and session settings.

### Administrator workspace

- View operations statistics on the administrator dashboard.
- Add, search, edit, and delete participants.
- Create and manage event records.
- Create and manage room assignments and capacity information.
- Publish and update announcements.
- Check participants in or out.
- Review participant, event, room, announcement, and attendance summaries.

## Technology

- **Language:** Python 3.12+
- **Desktop and web UI:** Flet
- **Additional dependencies:** requests, openpyxl, and rich
- **Current data layer:** In-memory prototype state

The Flet application is located in `GUI/src`, while `main.py` is the repository entry point.

## Project Structure

```text
Registration-App/
├── main.py                 # Application entry point
├── requirements.txt        # Python dependencies
├── activate_env.bat        # Windows virtual-environment setup helper
├── GUI/
│   ├── pyproject.toml      # Flet project configuration
│   └── src/
│       ├── main.py         # Flet entry point
│       ├── application.py  # Application controller
│       ├── app_state.py    # In-memory application state
│       ├── auth_service.py # Demo authentication service
│       ├── data.py         # Seed events, rooms, and participants
│       └── views/          # Participant and administrator screens
└── Documentation/
    ├── Diagrams/           # UML and entity relationship diagrams
    └── Latex_files/        # Project reports and presentations
```

## Requirements

- Python 3.12 or newer
- Windows, macOS, or Linux
- Internet access only if needed to install Python packages

## Installation

From the repository root:

```bash
python -m venv .venv
```

Activate the environment:

**Windows**

```bat
.venv\Scripts\activate
```

**macOS/Linux**

```bash
source .venv/bin/activate
```

Install the dependencies:

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

On Windows, `activate_env.bat` creates the virtual environment, installs `requirements.txt`, and opens an activated command prompt.

## Run the Application

With the virtual environment active, run:

```bash
python main.py
```

You can also run the Flet entry point directly:

```bash
python GUI/src/main.py
```

## Demo Accounts

Use these accounts to explore the role-specific workspaces:

| Role | Email | Password |
|---|---|---|
| Administrator | `admin@triterminal.test` | `Admin123!` |
| Participant | `alex.morgan@example.com` | `Participant123!` |

Newly registered accounts receive the participant role. Registration and account changes are kept only for the current application session.

## Prototype Limitations

- Data is not persisted to a database or external service.
- Demo authentication does not use secure password hashing or server-side authorization.
- The event map is currently a venue-information placeholder.
- Changes made through the interface are reset when the app closes.

Before production use, authentication and data operations should be moved to a secure backend with persistent storage and authorization enforced on every protected request.

## Team

- Eduardo J. Matos Perez - Programmer
- Christian Pagan Calder - Team Leader
- Bryan Rivera Rivera - Systems Analyst
- Andres Arocho Nunez - Retriever

## Documentation

- [System design diagrams](Documentation/Diagrams)
- [Project development phases](Documentation/Latex_files/Fases_of_work)
- [Versions and functionality reports](Documentation/Latex_files/Versiones_y_Funcionalidades)
