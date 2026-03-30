from typing import List, Optional, Dict, Any, Union
from pydantic import BaseModel, Field, validator
from datetime import datetime
from enum import Enum

class PriorityLevel(str, Enum):
    ROUTINE = "Routine"
    URGENT = "Urgent"
    EMERGENCY = "Emergency"
    CRITICAL = "Critical"

class EntityConfidence(BaseModel):
    value: str
    confidence: float
    source_text: str
    start: int
    end: int

class ClinicalEntity(BaseModel):
    entity_type: str  # diagnosis, symptom, medication, procedure
    name: str
    code: Optional[str] = None
    system: Optional[str] = None
    confidence: float
    evidence: str
    metadata: Dict[str, Any] = {}

class EvidenceBlock(BaseModel):
    category: str  # diagnosis_support, severity_proof, step_therapy, failure_proof
    text: str
    source_reference: str
    importance_score: float

class MedicalNecessityResponse(BaseModel):
    necessity_score: float
    justification_summary: str
    supporting_evidence: List[EvidenceBlock]
    missing_evidence: List[str]

class RiskAssessment(BaseModel):
    priority: PriorityLevel
    escalation_flags: List[str]
    risk_score: float
    clinical_signals: List[Dict[str, Any]]

class ClinicalProcessOutput(BaseModel):
    request_id: str
    patient_id: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)
    extracted_entities: List[ClinicalEntity]
    normalized_codes: Dict[str, List[Dict[str, Any]]]  # ICD-10, CPT
    medical_necessity: MedicalNecessityResponse
    risk_assessment: RiskAssessment
    raw_context_buffer: str
    ocr_confidence: Optional[float] = None
    quality_metrics: Dict[str, Any] = {}

class FHIRIngestionRequest(BaseModel):
    patient_data: Optional[Dict[str, Any]] = None
    observations: Optional[List[Dict[str, Any]]] = []
    conditions: Optional[List[Dict[str, Any]]] = []
    medications: Optional[List[Dict[str, Any]]] = []
    procedures: Optional[List[Dict[str, Any]]] = []
