# Stop any running instances first
taskkill /f /im node.exe /t 2>$null
taskkill /f /im python.exe /t 2>$null

Write-Host "🚀 Launching AutoAuth Multi-Agent Ecosystem..." -ForegroundColor Cyan

# 1. Start Back-end Agents & Orchestrator (9 Services)
Write-Host "🔹 Starting AI Agents & Payer Gateway..." -ForegroundColor Blue
Start-Process powershell -ArgumentList "-NoExit -Command cd c:\Users\shiva\OneDrive\Desktop\hackathon; python -m clinical_agent.main; python -m policy_agent.main; python -m compliance_agent.main; python -m risk_agent.main; python -m debate_system.main; python -m appeal_agent.main; python -m submission_agent.main; python -m payer_system.main; python -m orchestrator.main" -WindowStyle Normal

# 2. Start EHR Frontend (Provider)
Write-Host "🔹 Starting EHR Dashboard (Port 5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit -Command cd c:\Users\shiva\OneDrive\Desktop\hackathon\ehr_frontend; npm run dev" -WindowStyle Normal

# 3. Start Payer Frontend (Insurance)
Write-Host "🔹 Starting Payer Dashboard (Port 5174)..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit -Command cd c:\Users\shiva\OneDrive\Desktop\hackathon\payer_frontend; npm run dev" -WindowStyle Normal

Write-Host "✅ All systems initiated." -ForegroundColor Green
Write-Host "EHR Link: http://localhost:5173"
Write-Host "Payer Link: http://localhost:5174"
