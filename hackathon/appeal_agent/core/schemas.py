from pydantic import BaseModel, Field  # type: ignore
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class AppealStatus(str, Enum):
    PENDING_GENERATION = "Pending Generation"
    DRAFT_READY = "Draft Ready"
    SUBMITTED = "Submitted"
    APPROVED_ON_APPEAL = "Approved on Appeal"
    FINAL_DENIAL = "Final Denial"

class DenialCategory(str, Enum):
    MEDICAL_NECESSITY = "Medical Necessity"
    INCOMPLETE_DOCUMENTATION = "Incomplete Documentation"
    STEP_THERAPY_FAILURE = "Step Therapy Failure"
    PLAN_EXCLUSION = "Plan Exclusion"
    ADMINISTRATIVE = "Administrative/Coding Error"

class ExtractedDenialReason(BaseModel):
    category: DenialCategory
    code: str
    description: str
    missing_elements: List[str] = []
    confidence_score: float

class EvidenceGap(BaseModel):
    requirement: str
    status: str # "Missing" or "Insufficient"
    clinical_point_of_failure: str
    suggested_evidence_type: str

class AppealCase(BaseModel):
    request_id: str
    patient_id: str
    payer_id: str
    denial_details: ExtractedDenialReason
    status: AppealStatus = AppealStatus.PENDING_GENERATION
    generated_letter: Optional[str] = None
    gaps_identified: List[EvidenceGap] = []
    created_at: datetime = Field(default_factory=datetime.utcnow)

class AppealSubmission(BaseModel):
    request_id: str
    final_letter_content: str
    submitted_by: str
    metadata: Dict[str, Any] = {}
