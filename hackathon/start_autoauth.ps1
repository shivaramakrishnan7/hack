echo "Starting AutoAuth Infrastructure..."

# Define ports and modules
$services = @(
    @{ name="Clinical Agent";    port=8000; module="clinical_agent.main" },
    @{ name="Policy Agent";      port=8001; module="policy_agent.main" },
    @{ name="Compliance Agent";  port=8002; module="compliance_agent.main" },
    @{ name="Risk Agent";        port=8003; module="risk_agent.main" },
    @{ name="Debate System";     port=8004; module="debate_system.main" },
    @{ name="Appeal Agent";      port=8005; module="appeal_agent.main" },
    @{ name="Submission Agent";  port=8006; module="submission_agent.main" },
    @{ name="Payer System";      port=8020; module="payer_system.main" },
    @{ name="Orchestrator";      port=8011; module="orchestrator.main" }
)

foreach ($svc in $services) {
    echo "Launching $($svc.name) on port $($svc.port)..."
    Start-Process python -ArgumentList "-m $($svc.module)" -NoNewWindow
}

echo "Infrastructure started. Waiting for initialization..."
Start-Sleep -Seconds 10
netstat -aon | findstr "800 8011 8020"
