from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class RiskLevel(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class RecommendationAction(str, Enum):
    PROCEDURE_APPROVED = "Proceed directly to submission"
    ENHANCE_EVIDENCE = "Add supporting documentation"
    URGENT_FAST_TRACK = "Escalate for immediate review"
    DELAY_SUBMISSION = "Delay submission for further evaluation"

class RiskFactor(BaseModel):
    factor_name: str
    impact: str  # e.g. "Negative", "Positive"
    description: str

class RiskInput(BaseModel):
    patient_id: str
    icd_codes: List[str]
    cpt_codes: List[str]
    illness_duration_days: int
    treatment_history: List[Dict[str, Any]]
    clinical_evidence: str
    policy_match_count: int  # result from Policy Agent
    policy_fail_count: int   # result from Policy Agent

class RiskEvaluationOutput(BaseModel):
    patient_id: str
    approval_probability: float  # percentage 0.0 to 1.0
    risk_level: RiskLevel
    is_emergency: bool = False
    priority_flag: bool = False
    key_risk_factors: List[RiskFactor]
    recommended_actions: List[RecommendationAction]
    feature_vector: Dict[str, float]  # internal summarized features
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    audit_id: str
