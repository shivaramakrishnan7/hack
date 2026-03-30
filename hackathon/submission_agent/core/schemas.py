from pydantic import BaseModel, Field 
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class PayerStatus(str, Enum):
    APPROVED = "Approved"
    DENIED = "Denied"
    PENDING = "Pending"
    INFO_REQUIRED = "Re-submission Required"

class SubmissionMode(str, Enum):
    DIRECT_FHIR = "Direct_FHIR_API"
    LEGACY_X12 = "Legacy_X12_278"
    MOCK_PAYER = "Mock_Payer_Service"
    FALLBACK_PDF = "Fallback_PDF_Email"

class PayerSubmissionRequest(BaseModel):
    request_id: str
    payer_id: str
    fhir_payload: Dict[str, Any]
    submission_mode: SubmissionMode = SubmissionMode.MOCK_PAYER
    metadata: Dict[str, Any] = {}

class PayerResponse(BaseModel):
    payer_tracking_id: str
    status: PayerStatus
    decision_reason: Optional[str] = None
    original_payer_response: Dict[str, Any]
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class SubmissionOutput(BaseModel):
    submission_id: str
    request_id: str
    status: PayerStatus
    mode_used: SubmissionMode
    payer_response: PayerResponse
    audit_trail: List[Dict[str, Any]] = []
    timestamp: datetime = Field(default_factory=datetime.utcnow)
