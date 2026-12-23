# ------------------------------------------------------------------------------
# End-to-end test of the Windows package, from the ZIP to a test report, the way a
# user on a fresh PC goes: extract, start-windows.bat, log in, run, stop.
#
# Usage:  powershell -ExecutionPolicy Bypass -File scripts/test-e2e-windows.ps1
#           -Zip <path>     package to test (default: dist\roboscope_offline_windows.zip)
#           -Environment    also set up the default test environment and run a browser
#                           test in it (needs internet, a few minutes)
#           -WithGit        leave Git on the PATH (default: a PC without Git)
#           -Keep           keep the test folder
#
# The app sees no Python, Node or Git of this PC, and a user profile of its own inside
# the test folder, so nothing is left behind. Port 8145 must be free.
# ASCII only: PowerShell 5.1 reads a script without BOM in the system code page.
# ------------------------------------------------------------------------------
param([string]$Zip, [switch]$Environment, [switch]$WithGit, [switch]$Keep)

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"
$ROOT = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not $Zip) { $Zip = Join-Path $ROOT "dist\roboscope_offline_windows.zip" }
$BASE = "http://127.0.0.1:8145"

# A space and parentheses: "Downloads\roboscope (1)" is what a second download is called.
# Short names: Windows starts no program whose path has 260 characters or more, and the
# browser of a test environment lies 190 below the profile. A real profile is shorter.
$testDir = Join-Path ([IO.Path]::GetTempPath()) "rbs (1) $([guid]::NewGuid().ToString('N').Substring(0,6))"
$log = Join-Path $testDir "app.log"
$script:failed = 0
$watch = [Diagnostics.Stopwatch]::StartNew()

function Assert-That([string]$What, $Ok, [string]$Detail = "") {
    if ($Ok) { Write-Host ("[ OK ] {0,5:n0}s  {1}" -f $watch.Elapsed.TotalSeconds, $What) }
    else { $script:failed++; Write-Host ("[FAIL] {0,5:n0}s  {1}  {2}" -f $watch.Elapsed.TotalSeconds, $What, $Detail) }
}

function Start-Bat([string]$Name, [string]$Output) {
    $psi = New-Object Diagnostics.ProcessStartInfo
    $psi.FileName = "$env:SystemRoot\System32\cmd.exe"
    # The same command line Explorer uses for a double-click. NUL: `pause` returns at once.
    $psi.Arguments = "/c `"`"$app\$Name`" < NUL > `"$Output`" 2>&1`""
    $psi.WorkingDirectory = $env:SystemRoot
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $sys = "$env:SystemRoot\System32"
    $path = "$sys;$env:SystemRoot;$sys\WindowsPowerShell\v1.0"
    if ($WithGit) { $path += ";" + (Split-Path (Get-Command git.exe).Source) }
    $keepVars = "SystemRoot", "SystemDrive", "windir", "ComSpec", "PATHEXT", "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE", "OS", "ProgramFiles", "ProgramData", "HTTPS_PROXY", "HTTP_PROXY", "NO_PROXY"
    $new = @{ PATH = $path; USERPROFILE = $profileDir; HOMEDRIVE = $profileDir.Substring(0, 2)
        HOMEPATH = $profileDir.Substring(2); LOCALAPPDATA = "$profileDir\AppData\Local"
        APPDATA = "$profileDir\AppData\Roaming"; TEMP = "$profileDir\Temp"; TMP = "$profileDir\Temp"
        OPEN_BROWSER = "0"; SECRET_KEY = "e2e-only-not-a-real-secret-key-0123456789" }
    foreach ($k in $keepVars) { $v = [Environment]::GetEnvironmentVariable($k); if ($v) { $new[$k] = $v } }
    $psi.EnvironmentVariables.Clear()
    foreach ($k in $new.Keys) { $psi.EnvironmentVariables[$k] = $new[$k] }
    return [Diagnostics.Process]::Start($psi)
}

function Invoke-Api([string]$Method, [string]$Path, $Body) {
    $p = @{ Method = $Method; Uri = "$BASE/api/v1$Path"; Headers = $script:headers; TimeoutSec = 30 }
    if ($Body) { $p.Body = ($Body | ConvertTo-Json); $p.ContentType = "application/json" }
    Invoke-RestMethod @p
}

function Wait-Until([scriptblock]$Condition, [int]$Seconds) {
    $end = (Get-Date).AddSeconds($Seconds)
    while ((Get-Date) -lt $end) {
        try { $r = & $Condition; if ($r) { return $r } } catch { }
        Start-Sleep -Milliseconds 500
    }
    return $null
}

function Get-Listener { @(Get-NetTCPConnection -State Listen -LocalPort 8145 -ErrorAction SilentlyContinue) }

function Get-AppProcess {
    @(Get-CimInstance Win32_Process | Where-Object {
        $_.ProcessId -ne $PID -and ("$($_.ExecutablePath) $($_.CommandLine)").Contains($app) })
}

function Invoke-Run([int]$RepoId, [string]$Target, $EnvId) {
    $body = @{ repository_id = $RepoId; target_path = $Target; runner_type = "subprocess"; timeout_seconds = 300 }
    if ($EnvId) { $body.environment_id = $EnvId }
    $run = Invoke-Api POST "/runs" $body
    Wait-Until { $r = Invoke-Api GET "/runs/$($run.id)"; if ($r.status -notin "pending", "running") { $r } } 300
}

# Why a run did not pass: the end of its output, which holds Robot Framework's message.
function Get-RunDetail($Run) {
    if ($Run.status -eq "passed") { return "" }
    $text = foreach ($stream in "stdout", "stderr") {
        try { "$(Invoke-Api GET "/runs/$($Run.id)/output?stream=$stream")" } catch { "$_" }
    }
    $text = "$text"
    "$($Run.status) $($Run.error_message)`n" + $text.Substring([Math]::Max(0, $text.Length - 3000))
}

if (Get-Listener) { throw "port 8145 is in use: stop the running RoboScope first" }
if (-not (Test-Path $Zip)) { throw "$Zip not found: run scripts\build-windows.ps1 first" }
New-Item -ItemType Directory -Force $testDir | Out-Null
$profileDir = Join-Path $testDir "u"
New-Item -ItemType Directory -Force "$profileDir\Temp", "$profileDir\AppData\Local", "$profileDir\AppData\Roaming" | Out-Null

$starter = $null
$app = $testDir
try {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($Zip, $testDir)
    $app = (Get-ChildItem $testDir -Directory | Where-Object { Test-Path "$($_.FullName)\start-windows.bat" }).FullName
    Assert-That "package extracted" $app

    # --- one click ---------------------------------------------------------------------
    $starter = Start-Bat "start-windows.bat" $log
    $health = Wait-Until { if ($starter.HasExited) { throw "exited" }; Invoke-RestMethod "$BASE/health" -TimeoutSec 5 } 300
    Assert-That "start-windows.bat alone installs and starts the app" $health "see app.log"
    if (-not $health) { throw "the app did not start" }

    $addresses = @(Get-Listener | ForEach-Object LocalAddress)
    Assert-That "reachable from this computer only" ("$addresses" -eq "127.0.0.1") "$addresses"
    $page = Invoke-WebRequest $BASE -UseBasicParsing
    Assert-That "web page is served" ($page.Content -match "<div id=.app.")

    $login = Invoke-RestMethod "$BASE/api/v1/auth/login" -Method POST -ContentType "application/json" `
        -Body '{"email":"admin@roboscope.local","password":"admin123"}'
    $script:headers = @{ Authorization = "Bearer $($login.access_token)" }
    Assert-That "login" $login.access_token

    # --- example project ---------------------------------------------------------------
    $can = Invoke-Api GET "/recordings/sessions/capabilities"
    Assert-That "Windows applications can be recorded" $can.desktop_windows_viable
    $repos = @(Invoke-Api GET "/repos" | ForEach-Object { $_ })
    $local = $repos | Where-Object repo_type -eq "local" | Select-Object -First 1
    Assert-That "example project exists" $local
    $git = $repos | Where-Object repo_type -eq "git" | Select-Object -First 1
    $state = Wait-Until { $r = Invoke-Api GET "/repos/$($git.id)"; if ($r.sync_status -in "success", "error") { $r } } 120
    if ($WithGit) { Assert-That "Git example project is cloned" ($state.sync_status -eq "success") $state.sync_error }
    else { Assert-That "without Git: says that Git is missing" ($state.sync_error -match "Git is not installed") $state.sync_error }

    foreach ($target in "api_testing/process_demo.robot", "data_processing/file_operations.robot") {
        $run = Invoke-Run $local.id $target
        Assert-That "run $target" ($run.status -eq "passed") (Get-RunDetail $run)
        $report = Wait-Until { @(Invoke-Api GET "/reports" | ForEach-Object { $_ }) | Where-Object execution_run_id -eq $run.id | Select-Object -First 1 } 30
        Assert-That "  its report: $($report.passed_tests) passed" ($report.passed_tests -gt 0 -and $report.failed_tests -eq 0)
    }

    # --- test environment, needs internet -------------------------------------------------
    if ($Environment) {
        $env1 = Invoke-Api POST "/environments/setup-default"
        $packages = Wait-Until {
            $p = @(Invoke-Api GET "/environments/$($env1.id)/packages" | ForEach-Object { $_ })
            if (-not ($p | Where-Object install_status -in "pending", "installing")) { $p }
        } 900
        $bad = @($packages | Where-Object install_status -ne "installed" | ForEach-Object { "$($_.package_name): $($_.install_error)" })
        Assert-That "default environment: $(@($packages).Count) packages" ($packages -and -not $bad) "$bad"
        # The browser is downloaded right after its package was marked as installed.
        $browser = Wait-Until { @(Invoke-Api GET "/environments/$($env1.id)/packages" | ForEach-Object { $_ }) | Where-Object rfbrowser_status -eq "ok" } 300
        Assert-That "its browser is installed" $browser
        $suite = "*** Settings ***`nLibrary    Browser`nLibrary    RoboScopeHeal`n`n*** Test Cases ***`nPage`n    New Browser    chromium    headless=True`n    New Page    data:text/html,<h1>Hi</h1>`n    Get Text    h1    ==    Hi`n"
        Invoke-Api POST "/explorer/$($local.id)/file" @{ path = "e2e_browser.robot"; content = $suite } | Out-Null
        $run = Invoke-Run $local.id "e2e_browser.robot" $env1.id
        Assert-That "browser test in it" ($run.status -eq "passed") (Get-RunDetail $run)
    }

    # --- second start, stop, start again ---------------------------------------------------
    $second = Start-Bat "start-windows.bat" (Join-Path $testDir "second.log")
    $ended = $second.WaitForExit(30000)
    Assert-That "a second start says the port is taken" ($ended -and $second.ExitCode -ne 0 -and (Get-Content "$testDir\second.log" -Raw) -match "already in use")
    if (-not $ended) { $second.Kill() }

    $stop = Start-Bat "stop-windows.bat" (Join-Path $testDir "stop.log")
    $null = $stop.WaitForExit(30000)
    $gone = Wait-Until { -not (Get-Listener) -and -not (Get-AppProcess) } 15
    Assert-That "stop-windows.bat ends the app and all its processes" $gone "$(Get-AppProcess | ForEach-Object Name)"

    $again = [Diagnostics.Stopwatch]::StartNew()
    $starter = Start-Bat "start-windows.bat" (Join-Path $testDir "again.log")
    $health = Wait-Until { Invoke-RestMethod "$BASE/health" -TimeoutSec 5 } 60
    $text = Get-Content (Join-Path $testDir "again.log") -Raw
    Assert-That "starts again without installing, $([int]$again.Elapsed.TotalSeconds)s" ($health -and $text -notmatch "Installing")
    $stop = Start-Bat "stop-windows.bat" (Join-Path $testDir "stop.log")
    $null = $stop.WaitForExit(30000)
    $null = Wait-Until { -not (Get-AppProcess) } 15
} catch {
    $script:failed++
    Write-Host "[FAIL] $_"
} finally {
    # Only processes of the test folder.
    Get-AppProcess | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    if ($script:failed -and (Test-Path $log)) { Write-Host "--- app.log"; Get-Content $log -Tail 40 }
    if ($Keep) { Write-Host "Kept: $testDir" }
    else { Start-Sleep 1; cmd /c "rd /s /q `"$testDir`" 2>nul"; if (Test-Path $testDir) { Write-Host "Could not remove all of $testDir" } }
}
Write-Host ("{0} after {1:n0}s" -f $(if ($script:failed) { "FAILED: $script:failed" } else { "PASSED" }), $watch.Elapsed.TotalSeconds)
exit [int]($script:failed -gt 0)
