from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class SubmissionStatus(str, Enum):
    READY = "Ready"
    NEEDS_IMPROVEMENT = "Needs Improvement"
    HOLD = "Hold"
    FAST_TRACK = "Fast-Track Submission"

class ConflictSeverity(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"

class Conflict(BaseModel):
    conflict_id: str
    conflict_type: str # e.g. "Duration Mismatch", "Policy vs Clinical Requirement"
    involved_agents: List[str]
    severity: ConflictSeverity
    description: str
    recommended_resolution: str

class DebateRound(BaseModel):
    round_number: int
    agent_outputs: Dict[str, Any]
    detected_conflicts: List[Conflict]
    consensus_score: float

class DebateInput(BaseModel):
    request_id: str
    patient_id: str
    icd_codes: List[str]
    cpt_codes: List[str]
    illness_duration_days: int
    treatment_history: List[Dict[str, Any]]
    clinical_evidence: str
    provider_info: Dict[str, Any]
    supporting_artifacts: List[str] = []

class FinalConsensusOutput(BaseModel):
    request_id: str
    submission_status: SubmissionStatus
    overall_confidence_score: float
    risk_adjusted_probability: float
    initial_outputs: Dict[str, Any]
    debate_history: List[DebateRound]
    final_conflicts: List[Conflict]
    recommendations: List[str]
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    audit_log_id: str
