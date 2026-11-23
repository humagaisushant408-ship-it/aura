# Start the robot agent and connect it to the Azure cloud.
#
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1          camera + sensors + chat
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Voice   also answers spoken questions
#   powershell -ExecutionPolicy Bypass -File robot\start_robot.ps1 -Body    uses the robot body (ESP32) over Wi-Fi
#                                                                    (its camera and face; same Wi-Fi as the laptop)
#
# Reads the robot token from .env.cloud (never printed). Keep this window open:
# the dashboard shows the robot online only while this runs. Ctrl+C stops it.
# Run only one agent at a time; two agents keep replacing each other.
param(
    [switch]$Voice,
    [switch]$Body,
    [string]$Server = "ws://your-vm.region.cloudapp.azure.com"
)

$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root ".env.cloud"
if (-not (Test-Path $envFile)) {
    Write-Host "Missing $envFile. It holds the cloud robot token; copy it from the team's private notes." -ForegroundColor Red
    exit 1
}
$line = Get-Content $envFile | Where-Object { $_ -match '^EMO_ROBOT_TOKEN=' } | Select-Object -First 1
if (-not $line) {
    Write-Host "No EMO_ROBOT_TOKEN line in $envFile." -ForegroundColor Red
    exit 1
}
$env:EMO_ROBOT_TOKEN = $line.Substring("EMO_ROBOT_TOKEN=".Length).Trim()

$agentArgs = @((Join-Path $root "robot\robot_agent.py"), "--server", $Server)
if ($Voice) { $agentArgs += "--voice" }
if ($Body) { $agentArgs += "--body" }

Write-Host "Connecting EMO-01 to $Server  (Ctrl+C to stop)" -ForegroundColor Cyan
python @agentArgs
