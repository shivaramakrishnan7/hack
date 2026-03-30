# AutoAuth Autonomous Agentic Orchestration System

The central brain of the AutoAuth platform, coordinating eight specialized AI agents into a high-integrity, event-driven pipeline that automates the entire medical prior authorization lifecycle.

## Multi-Agent Event-Driven Pipeline

The orchestrator manages the clinical transaction flow securely from the EHR input to payer submission:

1.  **Ingestion & Clinical Analysis**: Receives clinical context and triggers the **Clinical Justification Agent** to extract CPT/ICD-10 entities and evidence blocks.
2.  **Parallel Risk Intelligence**: Simultanously triggers the **Risk Intelligence Agent** to derive evidence completeness scores and detect life-critical emergency flags.
3.  **Policy & Compliance Mapping**: Once clinical context is established, the **Policy Agent** and **Compliance Agent** perform deterministic rule-based validation and FHIR standardization (`AuthorizationRequest`).
4.  **Multi-Agent Debate System**: Aggregates all previous findings into a parallel reasoning loop to identify and resolve logical conflicts (e.g., Clinical duration vs Policy requirement).
5.  **Autonomous Decision Engine**: 
    - **Ready**: Forwards the validated FHIR payload to the **Submission Agent**.
    - **Fast-Track**: Bypasses traditional review loops for emergencies.
    - **Needs Improvement**: Returns detailed feedback to the provider.
6.  **Payer Connectivity**: The **Submission Agent** maps and transmits the request via FHIR APIs or legacy X12 278 transactions.
7.  **Automatic Appeal Recovery**: If the payer denies the request, an event-trigger activates the **Appeal System** to auto-generate a physician-grade clinical rebuttal letter based on evidence gaps.

## Advanced Data Flow

```mermaid
graph TD
    A[EHR Input] --> B[Clinical Agent]
    A --> C[Risk Agent]
    B --> D[Policy Agent]
    B --> E[Compliance Agent]
    D & E & C --> F[Multi-Agent Debate System]
    F --> G[Decision Engine]
    G -- Ready --> H[Submission Agent]
    G -- Hold --> I[EHR Dashboard Feedback]
    H --> J[Payer Portal]
    J -- Denied --> K[Appeal Recovery Loop]
```

## Running the Orchestrator

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI orchestrator (listening on port 8010):
   ```bash
   python -m orchestrator.main
   ```

## Example API Request

```json
POST /orchestrator/run
{
    "request_id": "REQ-101",
    "patient_id": "P556",
    "clinical_context": {
        "symptoms": "Moderate knee pain",
        "procedure": "Knee Arthroscopy",
        "duration": "10 days"
    },
    "payer_id": "BLUE_CROSS"
}
```
The orchestrator will iteratively process this via the full multi-agent loop and return a `UnifiedOrchestrationResult` containing the final decision and a full `trace_log` of each agent's contribution.
