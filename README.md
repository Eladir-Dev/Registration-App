# TriTerminal

- **Universidad:** Universidad de Puerto Rico en Bayamón (UPRB)
- **Departamento:** Ciencias de Cómputos
- **Curso:** SICI-4430-VH1 — Gerencia de Proyectos de Sistemas de Información
- **Semestre:** C61

TriTerminal es una aplicación para el registro y las operaciones de eventos. Incluye espacios para participantes y administradores, con datos de demostración locales e integración de lectura con una API para consultar eventos.

## Funcionalidades

### Participantes

- Crear una cuenta e iniciar sesión.
- Consultar eventos, detalles y anuncios.
- Registrar asistencia y consultar información de alojamiento.
- Ver información del lugar y actualizar el perfil.

### Administración

- Consultar el panel de operaciones y los informes de la sesión.
- Administrar participantes, áreas, habitaciones, actividades y anuncios.
- Registrar la asistencia de participantes.
- Consultar los eventos disponibles desde la API.

## Tecnología y estructura

- **Lenguaje:** Python 3.12 o posterior.
- **Interfaz:** Flet.
- **Dependencias:** Flet, httpx2, requests, openpyxl y rich.
- **Datos:** participantes, áreas, habitaciones, actividades y formularios se consultan/guardan mediante la API; anuncios y asistencia permanecen en memoria durante la sesión.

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

`run_main.py` inicia la aplicación desde `Code/src`. `Code/pyproject.toml` define la configuración de Flet y sus dependencias de desarrollo.

## Requisitos

- Python 3.12 o posterior y pip.
- Una API disponible para consultar eventos.
- Una clave Fernet valida para cifrar las credenciales de usuarios.
- Para generar la aplicación Android: Flet CLI, Java JDK y Android SDK configurados.
- Windows, macOS o Linux para desarrollo.

## Instalación y ejecución

Desde la raíz del repositorio, instala las dependencias en tu entorno de Python:

```bash
python -m pip install -r requirements.txt
python -m pip install flet-cli
```

Configura `API_BASE_URL` con la dirección base de la API antes de iniciar la aplicación. También configura `USER_ENCRYPTION_KEY` con una clave Fernet válida. Por ejemplo:

**Windows PowerShell**

```powershell
$env:API_BASE_URL = "http://localhost:8000"
$env:USER_ENCRYPTION_KEY = "pegue-aqui-una-clave-fernet-valida"
python run_main.py
```

**macOS/Linux**

```bash
export API_BASE_URL="http://localhost:8000"
export USER_ENCRYPTION_KEY="pegue-aqui-una-clave-fernet-valida"
python run_main.py
```

Puedes crear una clave valida con:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

La aplicación consulta eventos mediante `GET /events` y usa `/participants`, `/area`, `/rooms` y `/activities` para los registros de participantes, áreas, habitaciones y actividades. Si una solicitud falla, la pantalla muestra el error y permite reintentar.

## Generar la aplicación Android

Instala y configura Java JDK y Android SDK en el equipo, además de las dependencias anteriores. Desde la raíz del repositorio, ejecuta:

```bash
flet build apk Code/src --module-name main -o artifacts/android-apk
```

Flet compila la aplicación y coloca el APK generado en `artifacts/android-apk`. La primera compilación puede requerir conexión a Internet para descargar componentes de la plataforma.

## Cuentas de demostración

| Rol | Correo | Contraseña |
|---|---|---|
| Administrador | `admin@triterminal.test` | `Admin123!` |
| Participante | `participant@triterminal.test` | `User123!` |

Las cuentas nuevas reciben el rol de participante. La autenticación local y las credenciales de demostración son solo para desarrollo; no sustituyen la autenticación y autorización del servidor en producción.

## Datos y limitaciones

- Las cuentas locales se conservan en las preferencias de Flet. Los cambios de anuncios y asistencia se mantienen en memoria y se pierden al cerrar la aplicación.
- El esquema actual de la API de habitaciones no incluye capacidad; el de actividades solo incluye área y descripción, no fecha ni hora.
- Los eventos se consultan desde la API, pero su administración desde la interfaz es de solo lectura.
- La consulta, creación e importación de formularios están habilitadas temporalmente para datos de prueba. Crear un formulario envía su ID de usuario, evento, URL de Google Sheets y mapeo de columnas a la API; cada formulario ofrece una acción para crear o actualizar sus participantes.
- Para producción se requiere autenticación y autorización verificadas por el servidor, además de almacenamiento persistente.

## Equipo

| Integrante | Puesto | Correo | GitHub |
|---|---|---|---|
| Eduardo J. Matos Perez | Programador | [ejmatosperez@gmail.com](mailto:ejmatosperez@gmail.com) | [@Eladir-Dev](https://github.com/Eladir-Dev) |
| Christian Pagan Calder | Líder de equipo | [Christian.pagan9@upr.edu](mailto:Christian.pagan9@upr.edu) | Pendiente de confirmar |
| Bryan Rivera Rivera | Analista de sistemas | [bryanriver420@gmail.com](mailto:bryanriver420@gmail.com) | [@Embher-dev](https://github.com/Embher-dev) |
| Andres Arocho Nunez | Retriever | [andres.arocho5@upr.edu](mailto:andres.arocho5@upr.edu) | [@StevenUlion](https://github.com/StevenUlion) |

## Documentación

- [Diagramas del sistema](Documentation/Diagrams)
- [Fases de desarrollo](Documentation/Latex_files/Fases_of_work)
- [Versiones y funcionalidades](Documentation/Latex_files/Versiones_y_Funcionalidades)
