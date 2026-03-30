from pydantic import BaseModel, Field  # type: ignore
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class ValidationStatus(str, Enum):
    VALID = "Valid"
    INVALID = "Invalid"
    WARNING = "Warning"

class ErrorSeverity(str, Enum):
    ERROR = "Error"
    WARNING = "Warning"

class ValidationError(BaseModel):
    field: str
    message: str
    severity: ErrorSeverity
    code: Optional[str] = None

class ProviderInfo(BaseModel):
    npi: str
    name: str
    taxonomy: str
    address: Optional[str] = None

class ComplianceRequest(BaseModel):
    request_id: str
    patient_id: str
    age: int
    gender: str
    icd_codes: List[str]
    cpt_codes: List[str]
    clinical_evidence: str
    provider_info: ProviderInfo
    metadata: Dict[str, Any] = {}
    supporting_artifacts: List[str] = []

class ComplianceOutput(BaseModel):
    request_id: str
    status: ValidationStatus
    errors: List[ValidationError]
    warnings: List[ValidationError]
    fhir_payload: Optional[Dict[str, Any]] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    audit_trail: List[Dict[str, Any]] = []
