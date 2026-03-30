# Stop any running instances first
taskkill /f /im node.exe /t 2>$null
taskkill /f /im python.exe /t 2>$null

Write-Host "Starting AutoAuth Ecosystem..."

$root = Get-Location

# 1. Start Backends
Start-Process python -ArgumentList "-m clinical_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m policy_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m compliance_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m risk_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m debate_system.main" -NoNewWindow
Start-Process python -ArgumentList "-m appeal_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m submission_agent.main" -NoNewWindow
Start-Process python -ArgumentList "-m payer_system.main" -NoNewWindow
Start-Process python -ArgumentList "-m orchestrator.main" -NoNewWindow

# 2. Start Frontends (in new windows for user visibility)
Start-Process powershell -ArgumentList "-NoExit -Command cd '$root\ehr_frontend'; npm run dev" -WindowStyle Normal
Start-Process powershell -ArgumentList "-NoExit -Command cd '$root\payer_frontend'; npm run dev" -WindowStyle Normal

Write-Host "Backends started in background."
Write-Host "Frontends started in visible PowerShell windows."
Write-Host "EHR (Provider): http://localhost:5173"
Write-Host "Payer (Insurance): http://localhost:5174"
