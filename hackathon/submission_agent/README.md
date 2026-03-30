# AutoAuth Submission Agent

The final gateway in the AutoAuth intelligence pipeline, providing the production-grade integration layer between the provider system and external payer portals.

## Key Features

- **Payer-Specific Integration Layer**: 
    - **Direct FHIR REST Support**: For modern payer portals that accept structured FHIR R4 resources.
    - **Legacy X12 278 Transformation**: Simplified mapping for payers utilizing legacy EDI healthcare claim standards.
    - **Mock Payer Service**: Integrated simulation for testing and development of prior-auth logic without live payer transmission.
- **Resiliency & Reliability**:
    - **Exponential Backoff Retries**: Automatically handles transient network issues and temporary payer API downtime.
    - **Circuit-Breaker Pattern**: Protects the system from continuous failures and potential cascading errors.
- **Standardized Response Normalization**: Automatically converts various payer responses (JSON, EDI, SOAP) into a unified internal **PayerStatus (Approved, Denied, Pending)**.
- **Audit & Regulatory Compliance**: Tracks each step of the transmission process including timestamps, retry attempts, and raw payer response payloads.
- **Fallback Mechanisms**: Supports automated switching to non-API channels (PDF/Email) if primary electronic submission fails.

## Project Structure

```bash
submission_agent/
├── core/             # Input/Output schemas and status enums
├── connectors/       # Connectivity logic (FHIR, X12, Mock)
├── handlers/         # Reliability logic (Retry, Backoff)
├── db/               # PostgreSQL schema for tracking (SQLAlchemy models)
└── main.py           # API Controller & Transmission Orchestrator
```

## Running the Agent

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (listening on port 8005):
   ```bash
   python -m submission_agent.main
   ```

## Example API Request

```json
POST /api/v1/submit
{
    "request_id": "REQ-7788",
    "payer_id": "BLUE_CROSS",
    "fhir_payload": {
        "resourceType": "Claim",
        "id": "29881-2023",
        "status": "active"
    },
    "submission_mode": "Mock_Payer_Service",
    "metadata": { "environment": "staging" }
}
```
If successful, the agent returns a **`payer_response`** with a tracking ID and finalized clinical decision.
