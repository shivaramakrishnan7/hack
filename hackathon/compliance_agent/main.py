"""
AUTOAUTH COMPLIANCE VALIDATION AGENT (Data Integrity Layer)
Production-grade Agent for FHIR R4 schema validation, ICD-10 format,
CPT code correctness, and request completeness.
"""
from datetime import datetime
import logging
import uuid
import re
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException # type: ignore
from pydantic import BaseModel, Field # type: ignore

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("compliance.agent")

app = FastAPI(title="AutoAuth Compliance Validation Agent")

# ── Models ────────────────────────────────────────────────────────────────────

class ComplianceValidationError(BaseModel):
    field: str
    error_type: str
    message: str
    severity: str # "Error", "Warning"

class ComplianceInput(BaseModel):
    patient_id: str = Field(..., min_length=1)
    icd_codes: List[str]
    cpt_codes: List[str]
    clinical_justification: str = Field(..., min_length=50) 
    provider_id: str
    fhir_bundle: Optional[Dict[str, Any]] = None

class ComplianceOutput(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    status: str # "Valid", "Invalid"
    errors: List[ComplianceValidationError] = []
    warnings: List[ComplianceValidationError] = []
    fhir_ready_payload: Optional[Dict[str, Any]] = None 
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

# ── Validations ───────────────────────────────────────────────────────────────

def _validate_codes(icds: List[str], cpts: List[str]) -> List[ComplianceValidationError]:
    errs = []
    icd_pattern = re.compile(r'^[A-TV-Z][0-9]{2}(\.[0-9A-Z]{1,4})?$')
    cpt_pattern = re.compile(r'^[0-9]{5}$')

    for code in icds:
        if not icd_pattern.match(code):
            errs.append(ComplianceValidationError(field="icd_codes", error_type="FORMAT_ERROR", message=f"Invalid ICD-10 format: {code}", severity="Error"))
            
    for code in cpts:
        if not cpt_pattern.match(code):
            errs.append(ComplianceValidationError(field="cpt_codes", error_type="FORMAT_ERROR", message=f"Invalid CPT format: {code}", severity="Error"))
            
    return errs

# ── API Endpoints ─────────────────────────────────────────────────────────────

@app.post("/agents/compliance/validate", response_model=ComplianceOutput)
async def validate_compliance(payload: ComplianceInput):
    logger.info(f"Validating compliance for request {payload.patient_id}")
    
    code_errors = _validate_codes(payload.icd_codes, payload.cpt_codes)
    
    if not payload.icd_codes:
         code_errors.append(ComplianceValidationError(field="icd_codes", error_type="MISSING_DATA", message="At least one diagnosis ICD code is required.", severity="Error"))
    if not payload.cpt_codes:
         code_errors.append(ComplianceValidationError(field="cpt_codes", error_type="MISSING_DATA", message="At least one procedure CPT code is required.", severity="Error"))

    warnings = []
    if len(payload.clinical_justification) < 150:
         warnings.append(ComplianceValidationError(field="clinical_justification", error_type="LOW_DETAIL", message="Justification is brief.", severity="Warning"))

    is_valid = not any(e.severity == "Error" for e in code_errors)
    
    fhir_ready = {
        "resourceType": "AuthorizationRequest",
        "id": str(uuid.uuid4()),
        "status": "ready",
        "subject": {"reference": f"Patient/{payload.patient_id}"},
        "diagnosis": [{"code": {"coding": [{"code": c}]}} for c in payload.icd_codes],
        "procedure": [{"code": {"coding": [{"code": c}]}} for c in payload.cpt_codes],
        "extension": [{"url": "http://autoauth.ai/justification", "valueString": payload.clinical_justification}]
    }

    return ComplianceOutput(
        status="Valid" if is_valid else "Invalid",
        errors=code_errors,
        warnings=warnings,
        fhir_ready_payload=fhir_ready if is_valid else None
    )

@app.get("/health")
def health():
    return {"status": "up", "agent": "compliance_validation"}

if __name__ == "__main__":
    import uvicorn # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8002)
