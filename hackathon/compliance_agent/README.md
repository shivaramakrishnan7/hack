# AutoAuth Compliance Validation Agent

The primary data-integrity layer for the AutoAuth system, ensuring all prior authorization requests are structurally complete, valid, and compliant with healthcare interoperability standards (FHIR) before submission.

## Key Features

- **Multi-Level Validation Architecture**:
    - **Pydantic Schema Validation**: Ensures required fields (NPI, ICD, CPT, patient ID) are present and correctly typed.
    - **Clinical Code Verification**: Regex and lookup-based validation for **ICD-10 (CMS pattern)** and **CPT** codes.
    - **Documentation Completeness**: Verifies clinical justification length and the presence of supporting artifacts (PDFs/Images).
    - **FHIR R4 Normalization**: Automatically transforms incoming clinical requests into valid **FHIR Claim** resources using the `fhir.resources` library.
- **Interoperability**: Validates the generated FHIR resource against strict structural schemas.
- **Internal Auditability**: Every validation step is recorded in an audit trail with detailed field-level error mapping and severity levels.
- **Warnings & Non-Blocking Issues**: Distinguishes between critical errors (which block submission) and warnings (which flags potential follow-ups).

## Project Structure

```bash
compliance_agent/
├── api/             # FastAPI request routing
├── core/            # Pydantic schemas for Compliance and FHIR
├── validators/      # Business logic for ICD/CPT and completeness 
├── mappers/         # FHIR Transformation logic (FHIR R4)
├── utils/           # Shared logging and audit utilities
└── main.py          # Entry point for the Compliance Agent
```

## Running the Agent

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (listening on port 8002):
   ```bash
   python -m compliance_agent.main
   ```

## Example API Request

```json
POST /api/v1/validate
{
    "request_id": "REQ-7788",
    "patient_id": "PAT-MJ-23",
    "age": 45,
    "gender": "male",
    "icd_codes": ["M54.5", "M51.26"],
    "cpt_codes": ["72148"],
    "clinical_evidence": "Patient presents with chronic lower back pain for 8 weeks, radiculopathy noted.",
    "provider_info": {
        "npi": "1234567890",
        "name": "Dr. Smith",
        "taxonomy": "Radiology"
    },
    "supporting_artifacts": ["scan_report.pdf"]
}
```
If valid, the agent will return a **`fhir_payload`** containing a standardized FHIR Claim resource ready for external submission APIs.
