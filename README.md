# Health Report Application

A FastAPI backend and a plain HTML/CSS/JavaScript frontend for importing lab CSV files, classifying records, and previewing or downloading one-page PDF reports.

## One-command setup and launch

Requirements: Git, Python 3, and Bash. From a Bash terminal, run:

```bash
curl -fsSL https://raw.githubusercontent.com/nguyenphamhoangvu852004/HealthReportApplication/main/run.sh | bash
```

The script clones the public repository into `HealthReportApplication` in the current directory (when needed), creates `backend/.venv`, installs `backend/requirements.txt`, starts FastAPI and the frontend server, then opens the UI when a browser opener is available.

- Frontend: the launcher prints its URL (normally <http://127.0.0.1:5500/index.html>; it chooses the next free port if 5500 is busy).
- Backend API: <http://127.0.0.1:8000>
- Interactive API docs: <http://127.0.0.1:8000/docs>

Press **Ctrl+C** in the Bash terminal to stop both servers. Logs and process state are stored in the ignored `.run/` folder.

To use a different install directory, set `HEALTHREPORT_APP_DIR` before running the script.
Set `HEALTHREPORT_NO_BROWSER=1` to keep the browser from opening automatically.

## Launcher commands

From the checkout directory:

```bash
./run.sh --help
./run.sh --stop
./run.sh --uninstall
```

`--stop` stops the backend and frontend started by the launcher. `--uninstall` stops them and deletes the entire `HealthReportApplication` folder, including its `.git` history, virtual environment, CSV, and generated reports. Copy or push anything you need to keep before using it. Running the default command again while both services are already up reuses their current ports instead of starting another copy.

## Run from an existing checkout

```bash
./run.sh
```

The same script creates the virtual environment and installs dependencies if needed, then starts both services.

## Docker Compose setup

Requirements: Docker Engine and the Docker Compose plugin.

```bash
docker compose up --build -d
```

Open <http://127.0.0.1:5500> to use the application. The API is at <http://127.0.0.1:8000> and its interactive docs are at <http://127.0.0.1:8000/docs>.

Stop and remove the containers and network with:

```bash
docker compose down
```

If port 5500 is already in use, choose another frontend port for both the container mapping and backend CORS setting:

```bash
FRONTEND_PORT=5501 docker compose up --build -d
```

Then open <http://127.0.0.1:5501>. Upload sessions are held in backend memory and expire after 30 minutes; no uploaded data is persisted by Compose.
