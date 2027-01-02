# ──────────────────────────────────────────────────────────────
# RoboScope — Build script for standalone offline Windows distribution
#
# Creates a self-contained directory 'dist/roboscope-offline-windows/'
# that can be zipped and deployed on a Windows machine without internet.
#
# Must be run on a Windows host so that pip resolves Windows-specific
# environment markers correctly (e.g. tzdata on sys_platform=='win32').
#
# Usage:  powershell -ExecutionPolicy Bypass -File scripts/build-windows.ps1
# ──────────────────────────────────────────────────────────────

$ErrorActionPreference = "Stop"

$UV_BASE = "https://github.com/astral-sh/uv/releases/latest/download"
$UV_ARCHIVE = "uv-x86_64-pc-windows-msvc.zip"
$UV_BIN_NAME = "uv-windows.exe"
$WHEEL_PLATFORM = "win_amd64"
$ZIP_NAME = "roboscope_offline_windows.zip"
$PYTHON_VERSION = "3.12"  # bundled; scripts\windows\install-windows.bat expects the same

$ROOT = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DIST = Join-Path $ROOT "dist\roboscope-offline-windows"

Write-Host "==> RoboScope Build (offline, windows)"
Write-Host "    Root: $ROOT"
Write-Host "    Dist: $DIST"
Write-Host ""

# ── 1. Clean previous build ──────────────────────────────────
if (Test-Path $DIST) {
    Remove-Item -Recurse -Force $DIST
}
New-Item -ItemType Directory -Force -Path $DIST | Out-Null

# ── 2. Build frontend ────────────────────────────────────────
Write-Host "==> Building frontend..."
Push-Location (Join-Path $ROOT "frontend")
try {
    # npm writes warnings to stderr; temporarily allow non-terminating errors
    $oldEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    npm ci --prefer-offline 2>&1 | ForEach-Object { "$_" }
    if ($LASTEXITCODE -ne 0) {
        npm install 2>&1 | ForEach-Object { "$_" }
    }
    npm run build 2>&1 | ForEach-Object { "$_" }
    $ErrorActionPreference = $oldEAP
    if ($LASTEXITCODE -ne 0) { throw "Frontend build failed" }
} finally {
    Pop-Location
}

# Copy built frontend into dist as frontend_dist/
Copy-Item -Recurse -Force (Join-Path $ROOT "frontend\dist") (Join-Path $DIST "frontend_dist")
Write-Host "    Frontend built: $DIST\frontend_dist"

# ── 3. Copy backend source ───────────────────────────────────
Write-Host "==> Copying backend..."
Copy-Item -Recurse -Force (Join-Path $ROOT "backend\src") (Join-Path $DIST "src")
Copy-Item -Force (Join-Path $ROOT "backend\pyproject.toml") $DIST

# Copy example test files for the seeded "Examples" project. As examples_dist: extracting an
# update must not overwrite the user's examples\ (src/repos/examples.py creates that one).
$examplesDir = Join-Path $ROOT "backend\examples"
if (Test-Path $examplesDir) {
    Copy-Item -Recurse -Force $examplesDir (Join-Path $DIST "examples_dist")
    Write-Host "    Examples: $DIST\examples_dist"
}

# Copy migrations if they exist
$migrationsDir = Join-Path $ROOT "backend\migrations"
if (Test-Path $migrationsDir) {
    Copy-Item -Recurse -Force $migrationsDir (Join-Path $DIST "migrations")
    $alembicIni = Join-Path $ROOT "backend\alembic.ini"
    if (Test-Path $alembicIni) {
        Copy-Item -Force $alembicIni $DIST
    }
}

# Leftovers of a local checkout
Get-ChildItem $DIST -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force

# Copy README
Copy-Item -Force (Join-Path $ROOT "scripts\dist-README.md") (Join-Path $DIST "README.md")
Write-Host "    README: $DIST\README.md"

# ── 3b. Download uv binary for Windows ───────────────────────
Write-Host "==> Downloading uv binary for windows..."
$uvBinDir = Join-Path $DIST "uv-bin"
New-Item -ItemType Directory -Force -Path $uvBinDir | Out-Null

$uvZipPath = Join-Path $uvBinDir $UV_ARCHIVE
$ProgressPreference = "SilentlyContinue"  # the progress bar makes PowerShell 5.1 downloads very slow
Invoke-WebRequest -Uri "$UV_BASE/$UV_ARCHIVE" -OutFile $uvZipPath -UseBasicParsing
Expand-Archive -Path $uvZipPath -DestinationPath $uvBinDir -Force
$UV = Join-Path $uvBinDir $UV_BIN_NAME
Move-Item -Force (Get-ChildItem -Path $uvBinDir -Recurse -Filter "uv.exe" | Select-Object -First 1).FullName $UV
Get-ChildItem -Path $uvBinDir -Exclude $UV_BIN_NAME | Remove-Item -Recurse -Force
Write-Host "    uv binary: $UV_BIN_NAME"

# ── 3c. Bundle Python ────────────────────────────────────────
# Users need no Python of their own, neither for the app nor for the test environments
# (start-windows.bat points uv at this folder). Kept in uv's own folder layout.
Write-Host "==> Bundling Python $PYTHON_VERSION..."
$pythonDir = Join-Path $DIST "python"
$oldEAP = $ErrorActionPreference
$ErrorActionPreference = "Continue"
$env:UV_PYTHON_INSTALL_REGISTRY = "0"
& $UV python install $PYTHON_VERSION --managed-python --no-bin --install-dir $pythonDir 2>&1 | ForEach-Object { "    $_" }
$pythonExit = $LASTEXITCODE
$ErrorActionPreference = $oldEAP
if ($pythonExit -ne 0) { throw "Python $PYTHON_VERSION could not be bundled" }
# uv's link python\cpython-3.12-... to the full version: Compress-Archive would store a second copy.
Get-ChildItem $pythonDir -Force -Directory |
    Where-Object { $_.Attributes -band [IO.FileAttributes]::ReparsePoint } |
    ForEach-Object { [IO.Directory]::Delete($_.FullName) }
Get-ChildItem $pythonDir -Force | Where-Object { $_.Name -like ".*" } | Remove-Item -Recurse -Force
if (@(Get-ChildItem $pythonDir -Directory).Count -ne 1) { throw "expected exactly one Python in $pythonDir" }

# ── 4. Download Python wheels for offline install ─────────────
Write-Host "==> Downloading Python wheels for windows ($WHEEL_PLATFORM)..."
$wheelsDir = Join-Path $DIST "wheels"
New-Item -ItemType Directory -Force -Path $wheelsDir | Out-Null

# Extract dependencies from pyproject.toml
$depsFile = Join-Path $env:TEMP "roboscope-deps-$([guid]::NewGuid().ToString('N').Substring(0,8)).txt"
$pyScript = Join-Path $env:TEMP "roboscope-read-deps.py"
# Write Python script to temp file to avoid PowerShell heredoc quoting issues
@'
import pathlib
try:
    import tomllib
except ModuleNotFoundError:
    try:
        import tomli as tomllib
    except ModuleNotFoundError:
        import sys
        lines = pathlib.Path("pyproject.toml").read_text().splitlines()
        in_deps = False
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("dependencies") and "=" in stripped:
                in_deps = True
                continue
            if in_deps:
                if stripped == "]":
                    break
                dep = stripped.strip(",").strip('"').strip("'")
                if dep and dep != "[":
                    print(dep)
        sys.exit(0)
data = tomllib.loads(pathlib.Path("pyproject.toml").read_text())
for dep in data["project"]["dependencies"]:
    print(dep)
'@ | Set-Content -Path $pyScript -Encoding UTF8

Push-Location (Join-Path $ROOT "backend")
try {
    python $pyScript | Out-File -FilePath $depsFile -Encoding UTF8
} finally {
    Pop-Location
}
# The CLI distribution's own dependencies (ADR-0004): its requirement line is
# stripped from the download pass below, so download its pins explicitly.
$cliDepsFile = Join-Path $env:TEMP "roboscope-cli-deps-$([guid]::NewGuid().ToString('N').Substring(0,8)).txt"
Push-Location (Join-Path $ROOT "cli")
try {
    python $pyScript | Out-File -FilePath $cliDepsFile -Encoding UTF8
} finally {
    Pop-Location
    Remove-Item -Force $pyScript -ErrorAction SilentlyContinue
}

# Windows: uvicorn[standard] includes uvloop which is Unix-only; strip extras
$reqFile = Join-Path $env:TEMP "roboscope-reqs-$([guid]::NewGuid().ToString('N').Substring(0,8)).txt"
(Get-Content $depsFile) -replace 'uvicorn\[standard\]', 'uvicorn' | Set-Content -Path $reqFile -Encoding UTF8

# Story HEAL-VENDORED — `robotframework-roboscopeheal` is in pyproject.toml's
# runtime deps so `uv sync` resolves it via [tool.uv.sources], but the
# package is NOT on PyPI yet. Passing the unfiltered deps file to
# `pip download` makes the resolver bail on the missing index entry,
# dropping every other wheel along with it (the breakage that hit main on
# 2026-06-01: "No matching distribution found for fastapi>=0.115.0").
# Strip the line for the download pass; the build produces the vendored
# wheel from source below so the offline install still resolves it via
# --find-links. The prefix also matches the in-repo CLI distribution
# `robotframework-roboscope` (ADR-0004), built the same way.
$pipDlReqFile = Join-Path $env:TEMP "roboscope-reqs-pipdl-$([guid]::NewGuid().ToString('N').Substring(0,8)).txt"
@((Get-Content $reqFile) | Where-Object { $_ -notmatch '^robotframework-roboscope(heal)?([<>=~!; ]|$)' }) + @(Get-Content $cliDepsFile) | Set-Content -Path $pipDlReqFile -Encoding UTF8

# pip writes warnings/progress to stderr; temporarily allow non-terminating errors
$oldEAP = $ErrorActionPreference
$ErrorActionPreference = "Continue"

# Wheels for the bundled Python only: nothing else ever installs them.
$abi = "cp$($PYTHON_VERSION -replace '\.','')"
Write-Host "    Downloading wheels for $WHEEL_PLATFORM (Python $PYTHON_VERSION)..."
python -m pip download `
    -r $pipDlReqFile `
    -d $wheelsDir `
    --platform $WHEEL_PLATFORM `
    --python-version $PYTHON_VERSION `
    --implementation cp `
    --abi $abi `
    --abi abi3 `
    --only-binary :all: `
    2>&1 | Select-String -Pattern "error|saved" -CaseSensitive:$false | ForEach-Object { $_.Line }

# Download for host platform — this is the critical step!
# Running natively on Windows, pip correctly resolves sys_platform=='win32'
# markers, pulling in tzdata, colorama, and other Windows-conditional deps.
Write-Host "    Downloading wheels for host platform (native Windows resolution)..."
python -m pip download -r $pipDlReqFile -d $wheelsDir 2>&1 | ForEach-Object { "$_" } | Out-Null

# Ensure conditional transitive deps are included
Write-Host "    Downloading conditional dependencies..."
foreach ($pkg in @("tomli>=2.0.0", "exceptiongroup>=1.0.0", "typing_extensions>=4.0.0", "greenlet>=3.1.0")) {
    python -m pip download $pkg -d $wheelsDir --no-deps 2>&1 | ForEach-Object { "$_" } | Out-Null
}

# Story HEAL-VENDORED — build the vendored robotframework-roboscopeheal
# wheel from source and drop it next to the pip-downloaded wheels so the
# offline `pip install --no-index --find-links=wheels` step resolves it.
# Mirrors the bash script's in-repo wheel loop. The CLI distribution
# `robotframework-roboscope` (cli/, ADR-0004) is built the same way; unlike
# the heal library it has no fallback, so a missing wheel aborts the build.
python -m pip install --quiet --upgrade build 2>&1 | Out-Null
$rfhealVendor = Join-Path $ROOT "backend\vendor\robotframework-roboscopeheal"
if (Test-Path $rfhealVendor) {
    Write-Host "    Building robotframework-roboscopeheal wheel from vendor..."
    Push-Location $rfhealVendor
    try {
        python -m build --wheel --outdir $wheelsDir 2>&1 | Select-String -Pattern "built|error|warn" -CaseSensitive:$false | ForEach-Object { $_.Line }
    } finally {
        Pop-Location
    }
} else {
    Write-Warning "$rfhealVendor missing -- heal library won't be in this Windows bundle."
}
Write-Host "    Building robotframework-roboscope (CLI) wheel from cli/..."
Push-Location (Join-Path $ROOT "cli")
try {
    python -m build --wheel --outdir $wheelsDir 2>&1 | Select-String -Pattern "built|error|warn" -CaseSensitive:$false | ForEach-Object { $_.Line }
} finally {
    Pop-Location
}
if (-not (Get-ChildItem -Path $wheelsDir -Filter "robotframework_roboscope-*.whl")) {
    throw "robotframework-roboscope wheel missing from $wheelsDir -- the offline install (--no-index) would fail."
}

$ErrorActionPreference = $oldEAP

# Save requirements for install scripts
Copy-Item -Force $reqFile (Join-Path $DIST "requirements.txt")
Remove-Item -Force $depsFile, $cliDepsFile, $reqFile, $pipDlReqFile -ErrorAction SilentlyContinue

$wheelCount = (Get-ChildItem -Path $wheelsDir -Filter "*.whl").Count
Write-Host "    Wheels: $wheelCount packages"

# ── 5. Create .env template ──────────────────────────────────
@"
# RoboScope Configuration
# Copy this to .env and adjust as needed.

# Database (SQLite default, no setup required)
DATABASE_URL=sqlite:///./roboscope.db

# Secret key for JWT tokens (change in production!)
SECRET_KEY=CHANGE-ME-IN-PRODUCTION

# Server. 127.0.0.1: reachable from this computer only (no firewall question).
# 0.0.0.0: reachable from the network, for a team server.
HOST=127.0.0.1
PORT=8145
DEBUG=false

# Logging
LOG_LEVEL=INFO
# LOG_FORMAT: text (default for standalone start) for human-readable
# console logs, or json for log shippers / Docker / CI.
LOG_FORMAT=text

# Open the app in the default browser after startup: 1 = always, 0 = never.
# Unset: only when start-windows.bat was double-clicked.
# OPEN_BROWSER=0

# Corporate network with a self-signed / MITM certificate authority?
# Preferred: SSL_CERT_FILE / NODE_EXTRA_CA_CERTS / GIT_SSL_CAINFO = your CA bundle.
# Escape hatch (AT YOUR OWN RISK): skip ALL certificate verification
# (uv, npm/Playwright, git, PyPI, AI providers, webhooks, SSO, Docker builds).
# INSECURE_TLS=true

# Directories (defaults shown, adjust if needed)
# WORKSPACE_DIR=~/.roboscope/workspace
# REPORTS_DIR=~/.roboscope/reports
# VENVS_DIR=~/.roboscope/venvs
"@ | Set-Content -Path (Join-Path $DIST ".env.example") -Encoding UTF8

# ── 6. Copy the Windows install/start/stop scripts ───────────
# One source for both bundles: scripts/windows/. Always CRLF: cmd.exe misreads LF files.
foreach ($bat in @("install-windows.bat", "start-windows.bat", "stop-windows.bat")) {
    $text = [IO.File]::ReadAllText((Join-Path $ROOT "scripts\windows\$bat"))
    [IO.File]::WriteAllText((Join-Path $DIST $bat), ($text -replace "`r?`n", "`r`n"), [Text.Encoding]::ASCII)
}

# ── 7. Create ZIP ─────────────────────────────────────────────
Write-Host ""
Write-Host "==> Creating ZIP archive..."
$zipPath = Join-Path $ROOT "dist\$ZIP_NAME"
if (Test-Path $zipPath) { Remove-Item -Force $zipPath }
Compress-Archive -Path $DIST -DestinationPath $zipPath -Force

Write-Host ""
Write-Host "==> Build complete!"
Write-Host "    Distribution: $zipPath"
Write-Host "    Directory:    $DIST"
Write-Host ""
Write-Host "To deploy on Windows:"
Write-Host "  1. Extract $ZIP_NAME"
Write-Host "  2. Double-click start-windows.bat (it installs by itself on the first start)"
