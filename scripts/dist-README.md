# RoboScope

Web-based Robot Framework Test Management Tool with Git integration, test execution, report analysis, environment management, and more.

## Quick Start

### 1. Install

**Linux / macOS:**
```bash
chmod +x install-mac-and-linux.sh
./install-mac-and-linux.sh
```

This creates a Python virtual environment and installs all dependencies.

**Windows:** nothing to do. Extract the ZIP and go on with step 2: the first start
installs RoboScope. You need no Python and no admin rights. (To install without
starting, run `install-windows.bat`.)

### 2. Start

**Linux / macOS:**
```bash
./start-mac-and-linux.sh
```

**Windows:** double-click `start-windows.bat`. The first start takes about a minute,
then your browser opens. If Windows shows a security warning because the file was
downloaded, choose "Run". Close the window to stop RoboScope.

### 3. Stop

**Linux / macOS:**
```bash
./stop-mac-and-linux.sh
```

**Windows:**
```
stop-windows.bat
```

### 4. Open

After RoboScope starts, the terminal prints a banner with the URL — look for:

```
========================================================
 *  RoboScope is running
    Open in your browser:  http://localhost:8145
========================================================
```

Open the printed URL in your browser. Default login:
- **Email:** `admin@roboscope.local`
- **Password:** `admin123`

> Change the admin password after first login via Settings > Users.

> **Tip:** set `OPEN_BROWSER=1` in `.env` to have RoboScope open the
> URL in your default browser automatically once it's ready. On Windows a
> double-click on `start-windows.bat` does so already; `OPEN_BROWSER=0` turns it off.

## Configuration

All settings are in the `.env` file (created automatically from `.env.example` on first install).

| Variable | Default | Description |
|----------|---------|-------------|
| `PORT` | `8145` | Server port |
| `HOST` | `0.0.0.0`, new Windows installations `127.0.0.1` | Bind address (`0.0.0.0` = all interfaces, for a team server; `127.0.0.1` = this computer only) |
| `DATABASE_URL` | `sqlite:///./roboscope.db` | Database connection string |
| `SECRET_KEY` | `CHANGE-ME-IN-PRODUCTION` | JWT signing key (change this!) |
| `DEBUG` | `false` | Enable debug mode |
| `LOG_LEVEL` | `INFO` | Logging level (`DEBUG`, `INFO`, `WARNING`, `ERROR`) |
| `LOG_FORMAT` | `text` (standalone) / `json` (Docker, CI) | Console log format. `text` is human-readable; `json` is for log shippers. |
| `OPEN_BROWSER` | _(off)_, on after a double-click on Windows | `1` opens the app URL in your default browser after startup, `0` never does. |
| `WORKSPACE_DIR` | `~/.roboscope/workspace` | Directory for cloned Git repositories |
| `REPORTS_DIR` | `~/.roboscope/reports` | Directory for test execution reports |
| `VENVS_DIR` | `~/.roboscope/venvs` | Directory for Python virtual environments |
| `INSECURE_TLS` | `false` | Ignore the whole TLS trust chain (corporate MITM proxies / self-signed certs) for uv, npm/Playwright, Git, PyPI, AI providers, webhooks, SSO and Docker builds. **At your own risk.** Prefer `SSL_CERT_FILE` / `NODE_EXTRA_CA_CERTS` / `GIT_SSL_CAINFO` with your CA bundle. |

### Changing the Port

Edit `.env` and change `PORT`:
```
PORT=9000
```

Then restart with `./start-mac-and-linux.sh` (or `start-windows.bat`).

### Using PostgreSQL Instead of SQLite

Edit `.env`:
```
DATABASE_URL=postgresql://user:password@localhost:5432/roboscope
```

Note: PostgreSQL requires the `psycopg2` driver. Install it with:
```bash
.venv/bin/pip install psycopg2-binary
```

## System Requirements

- **Python 3.11 or higher** (3.12 recommended) on Linux and macOS. On Windows it comes along: inside the offline package, or as a download into this folder with the online package
- **Git**, only for projects that live in a Git repository
- **No additional services required** (SQLite database, in-process task executor)
- **Supported platforms:** Linux (x86_64), macOS (Intel & Apple Silicon), Windows (x64)

### Checking Your Python Version

```bash
python3 --version
```

If you have multiple Python versions, you can specify which one to use before running `install-mac-and-linux.sh`:
```bash
# Use a specific Python version
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Features

- **Repository Management** — Clone and sync Git repositories, browse branches
- **Test Explorer** — Browse test files, view Robot Framework test cases and keywords
- **Test Execution** — Run tests via subprocess or Docker, with scheduling support
- **Environment Management** — Manage Python virtual environments, packages, and variables
- **Report Analysis** — Parse Robot Framework output.xml, compare test runs
- **Statistics & KPIs** — Success rates, trends, flaky test detection, deep analysis
- **Role-Based Access** — Viewer, Runner, Editor, Admin roles
- **Multi-Language UI** — English, German, French, Spanish
- **API Documentation** — Interactive Swagger UI at `/api/v1/docs`

## API

- **Swagger UI:** http://localhost:8145/api/v1/docs
- **ReDoc:** http://localhost:8145/api/v1/redoc
- **Health check:** http://localhost:8145/health

## FAQ — Common Problems

### "command not found: python3"

Python 3 is not installed or not in your PATH.

- **macOS:** `brew install python@3.12` or download from https://www.python.org/downloads/
- **Linux:** `sudo apt install python3` (Debian/Ubuntu) or `sudo dnf install python3` (Fedora)
- **Windows:** not needed, `install-windows.bat` brings its own Python

### "ImportError: cannot import name 'StrEnum' from 'enum'"

You are running Python 3.10 or older. This has been fixed — if you see this error, you have an outdated version of RoboScope. Download the latest release.

### "ImportError: cannot import name 'UTC' from 'datetime'"

Same as above — you need a newer build of RoboScope. This was fixed for Python 3.10 compatibility.

### "ERROR: ... is not a supported wheel on this platform"

This can happen with the **offline** distribution if the bundled wheels don't include your platform. Solutions:
1. Use the **online** distribution instead (it downloads the correct wheels for your platform)
2. Ensure you're using a supported platform (Linux x86_64, macOS ARM/Intel, Windows x64)
3. Try upgrading pip: `.venv/bin/pip install --upgrade pip`

### "ERROR: Could not find a version that satisfies the requirement ..."

**Offline distribution:** The required wheel is missing. Use the online distribution instead.

**Online distribution:** Check your internet connection. If you're behind a proxy:
```bash
.venv/bin/pip install -r requirements.txt --proxy http://proxy:port
```

### "Address already in use" / "Port 8145 is already in use"

Another process is using port 8145. Either:
1. Stop the other process: `kill $(lsof -ti:8145)` (Linux/macOS)
2. Change the port in `.env`: `PORT=9000`

### "Git is not installed on this computer"

RoboScope runs without Git, but it cannot clone or sync Git repositories. Install Git
(Windows: https://git-scm.com/downloads) and restart RoboScope.

### Browser tests fail with "Executable doesn't exist"

The browser is a separate download that runs after `robotframework-browser-batteries`
was installed. If the computer was offline then, open **Environments** and start the
browser setup beside the package.

### "Error: Run ./install-mac-and-linux.sh first."

You need to run the install script before starting. It creates the virtual environment and installs dependencies.

### The page loads but shows a blank white screen

1. **Hard refresh** your browser: `Ctrl+Shift+R` (Windows/Linux) or `Cmd+Shift+R` (macOS)
2. **Clear browser cache** or try an incognito/private window
3. Check the browser console (`F12` > Console) for JavaScript errors

### "CSRF" or "CORS" errors in the browser console

If accessing RoboScope from a different hostname than `localhost`, add the hostname to the CORS configuration. Edit `.env`:
```
CORS_ORIGINS=["http://your-hostname:8145"]
```

### Database is locked (SQLite)

SQLite doesn't support concurrent writes well. This can happen under heavy load:
1. Ensure only one RoboScope instance is running
2. For production with multiple users, switch to PostgreSQL (see Configuration section above)

### How do I reset the admin password?

Log in as admin, go to **Settings > Users**, and use the password reset button. If you're locked out:
```bash
# Delete the database and restart (creates fresh admin)
rm roboscope.db
./start-mac-and-linux.sh
```

### How do I back up my data?

The SQLite database file is `roboscope.db` in the installation directory. Simply copy it:
```bash
cp roboscope.db roboscope-backup-$(date +%Y%m%d).db
```

### How do I update RoboScope?

1. Back up your `roboscope.db` and `.env` files
2. Extract the new release over the existing directory
3. Run `./install-mac-and-linux.sh` again to update dependencies
4. Run `./start-mac-and-linux.sh`

On Windows, stop RoboScope, extract the new release over the directory and start it:
`start-windows.bat` notices the new release and updates the dependencies.

Your database, your configuration and everything in `examples/` will be preserved.

## Directory Structure

```
roboscope/
├── src/              # Backend application source
├── frontend_dist/    # Pre-built frontend (HTML, JS, CSS)
├── examples_dist/    # Example tests of this release
├── examples/         # Your copy of them (created on first start, never overwritten)
├── migrations/       # Database migration scripts
├── wheels/           # Python wheels for offline install (offline version only)
├── python/           # Python for Windows (created by the installer in the online version)
├── .env.example      # Configuration template
├── .env              # Your configuration (created by install script)
├── requirements.txt  # Python dependencies
├── install-mac-and-linux.sh   # Install script (Linux/macOS)
├── install-windows.bat        # Install script (Windows)
├── start-mac-and-linux.sh     # Start script (Linux/macOS)
├── start-windows.bat          # Start script (Windows)
├── stop-mac-and-linux.sh      # Stop script (Linux/macOS)
├── stop-windows.bat           # Stop script (Windows)
├── roboscope.db         # SQLite database (created on first run)
└── .venv/            # Python virtual environment (created by install script)
```

## License

Licensed under the [Apache License 2.0](LICENSE). Copyright 2026 viadee Unternehmensberatung AG.
