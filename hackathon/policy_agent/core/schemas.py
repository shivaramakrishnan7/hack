from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum

class ComplianceStatus(str, Enum):
    APPROVED = "Approved"
    REJECTED = "Rejected"
    NEEDS_MORE_INFO = "Needs More Info"

class RuleCategory(str, Enum):
    CPT_ICD_MAPPING = "CPT_ICD_Mapping"
    MEDICAL_NECESSITY = "Medical_Necessity"
    STEP_THERAPY = "Step_Therapy"
    CONTRAINDICATION = "Contraindication"
    DEMOGRAPHIC = "Demographic"
    FREQUENCY = "Frequency"

# Input Schema from Clinical Agent
class PatientClinicalInput(BaseModel):
    patient_id: str
    icd_codes: List[str]
    cpt_codes: List[str]
    age: int
    gender: str
    treatment_history: List[Dict[str, Any]]
    illness_duration_days: int
    vital_signs: Dict[str, Any] = {}
    supporting_evidence: List[str] = []

# Policy Rule Schema (Structured JSON from Knowledge Base)
class PolicyRule(BaseModel):
    rule_id: str
    category: RuleCategory
    cpt_code: Optional[str] = None
    allowed_icd: List[str] = []
    min_duration_days: int = 0
    severity_threshold: Optional[str] = None
    required_prior_treatments: List[str] = []
    contraindicated_conditions: List[str] = []
    age_range: Optional[tuple] = None
    max_frequency_per_year: Optional[int] = None
    description: str

# Result Schema
class ValidationResult(BaseModel):
    rule_id: str
    category: RuleCategory
    status: bool  # True for Pass, False for Fail
    reasoning: str
    matched_clause: Optional[str] = None

class PolicyEvaluationOutput(BaseModel):
    patient_id: str
    overall_status: ComplianceStatus
    confidence_score: float
    passed_rules: List[ValidationResult]
    failed_rules: List[ValidationResult]
    llm_explanation: str
    audit_trail: List[Dict[str, Any]]
    metadata: Dict[str, Any] = {}
