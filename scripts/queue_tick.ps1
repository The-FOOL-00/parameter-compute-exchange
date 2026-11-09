# Queue tick (Path B / native Windows): register once with:
#   schtasks /Create /SC MINUTE /MO 15 /TN ptc_queue_tick ^
#     /TR "powershell -ExecutionPolicy Bypass -File C:\path\to\research_2\scripts\queue_tick.ps1"
$repo = Split-Path $PSScriptRoot -Parent
Set-Location $repo
$ts = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
Add-Content ops\STATUS.md "[$ts] tick"
$running = Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
  Where-Object { $_.CommandLine -match "src.ptc.orchestrator" }
foreach ($plan in (Get-Content queue\ACTIVE_PLANS -ErrorAction SilentlyContinue)) {
  if (-not $plan -or $plan.StartsWith("#")) { continue }
  if ($running) { Add-Content ops\STATUS.md "[$ts] orchestrator already running"; continue }
  Add-Content ops\STATUS.md "[$ts] advancing $plan"
  & python -m src.ptc.orchestrator --plan $plan *>> "logs\tick_$(Get-Date -Format yyyy-MM-dd).log"
}
