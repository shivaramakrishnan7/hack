from pydantic import BaseModel, Field  # type: ignore
from typing import List, Optional, Dict, Any, Union
from enum import Enum
from datetime import datetime

class OrchestrationStatus(str, Enum):
    IDLE = "Idle"
    PROCESSING = "Processing"
    COMPLETED = "Completed"
    FAILED = "Failed"
    RECOVERY_ACTIVE = "Recovery/Appeal Active"

class OrchestrationInput(BaseModel):
    request_id: str
    patient_id: str
    clinical_context: Dict[str, Any]
    payer_id: str
    submission_mode: str = "Mock_Payer_Service"

class OrchestrationStep(BaseModel):
    agent_name: str
    status: str
    output: Any
    timestamp: datetime = Field(default_factory=datetime.utcnow)

class UnifiedOrchestrationResult(BaseModel):
    request_id: str
    overall_status: OrchestrationStatus
    final_decision: str # "Ready", "Needs Improvement", "Hold", "Fast-Track"
    confidence_score: float
    risk_level: str
    submission_details: Optional[Dict[str, Any]] = None
    appeal_details: Optional[Dict[str, Any]] = None
    trace_log: List[OrchestrationStep] = []
    timestamp: datetime = Field(default_factory=datetime.utcnow)
