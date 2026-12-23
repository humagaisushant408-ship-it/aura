# Start the robot agent and connect it to the Azure cloud, or to the containers on this laptop.
#
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1          camera + sensors + chat
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Voice   also answers spoken questions
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Body    uses the robot body (ESP32) over Wi-Fi
#                                                                    (its camera and face; same Wi-Fi as the laptop)
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Voice -WakeWord emo   only answers "EMO, ..." (noisy rooms)
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Local   connects to http://localhost instead of Azure
#                                                                    (run 'docker compose up -d' first; combine with -Body)
#
# Reads the robot token (and EMO_SERVER, the cloud address) from .env.cloud, or the token from .env with -Local (never printed). Keep this window open:
# the dashboard shows the robot online only while this runs. Ctrl+C stops it.
# Run only one agent at a time; two agents keep replacing each other.
param(
    [switch]$Voice,
    [switch]$Body,
    [switch]$Local,
    [switch]$LaptopVoice,
    [string]$WakeWord = "",
    [string]$Server = ""        # empty: read EMO_SERVER from .env.cloud
)

$root = Split-Path $PSScriptRoot -Parent
if ($Local) {
    $envFile = Join-Path $root ".env"                 # the token the local containers use
    if (-not $PSBoundParameters.ContainsKey("Server")) { $Server = "ws://localhost" }
} else {
    $envFile = Join-Path $root ".env.cloud"
}
if (-not (Test-Path $envFile)) {
    Write-Host "Missing $envFile. It holds the robot token; copy it from the team's private notes." -ForegroundColor Red
    exit 1
}
$line = Get-Content $envFile | Where-Object { $_ -match '^EMO_ROBOT_TOKEN=' } | Select-Object -First 1
if (-not $line) {
    Write-Host "No EMO_ROBOT_TOKEN line in $envFile." -ForegroundColor Red
    exit 1
}
$env:EMO_ROBOT_TOKEN = $line.Substring("EMO_ROBOT_TOKEN=".Length).Trim()
if (-not $Server) {
    $serverLine = Get-Content $envFile | Where-Object { $_ -match '^EMO_SERVER=' } | Select-Object -First 1
    if ($serverLine) { $Server = $serverLine.Substring("EMO_SERVER=".Length).Trim() }
}
if (-not $Server) {
    Write-Host "No server address. Add a line EMO_SERVER=ws://<your server> to $envFile, or pass -Server." -ForegroundColor Red
    exit 1
}

$agentArgs = @((Join-Path $root "robot\robot_agent.py"), "--server", $Server)
if ($Voice) { $agentArgs += "--voice" }
if ($Body) { $agentArgs += "--body" }
if ($LaptopVoice) { $agentArgs += "--laptop-voice" }   # laptop mic + speaker, EMO's face and camera
if ($WakeWord) { $agentArgs += @("--wake-word", $WakeWord) }

Write-Host "Connecting EMO-01 to $Server  (Ctrl+C to stop)" -ForegroundColor Cyan
python @agentArgs
