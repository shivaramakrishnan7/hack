import logging
from typing import List, Dict, Any, Optional
import datetime
import uuid

from ..core.schemas import ClinicalProcessOutput, PriorityLevel, RiskAssessment, ClinicalEntity
from ..processing.document import DocumentProcessor
from ..nlp.pipeline import ClinicalNLP
from ..linking.faiss_search import MedicalConceptLinker
from ..engines.necessity import MedicalNecessityEngine
from ..prioritization.module import PrioritizationModule
from ..core.config import settings

# Setup logger
logger = logging.getLogger(__name__)

async def process_clinical_request(
    request_id: str,
    fhir_payload: Dict[str, Any],
    file_paths: List[str],
    priority: PriorityLevel = PriorityLevel.ROUTINE
) -> ClinicalProcessOutput:
    """
    Orchestrates the entire Clinical Justification Agent processing pipeline.
    """
    logger.info(f"Processing clinical request: {request_id}")
    
    # 1. Initialize Pipelines
    doc_processor = DocumentProcessor(tesseract_path=settings.TESSERACT_PATH)
    nlp_pipeline = ClinicalNLP(model_name=settings.MEDSPACY_MODEL_NAME)
    concept_linker = MedicalConceptLinker(model_name=settings.CLINICAL_BERT_MODEL)
    necessity_engine = MedicalNecessityEngine()
    prioritization_module = PrioritizationModule()

    # 2. Extract Unstructured Text (Multi-modal Pipeline)
    unified_context_buffer: str = ""
    ocr_confidences: List[float] = []
    
    for path in file_paths:
        doc_result = doc_processor.process_file(path)
        unified_context_buffer += doc_result.get("text", "") + "\n\n"
        if "ocr_confidence" in doc_result:
            ocr_confidences.append(doc_result["ocr_confidence"])

    # 3. Incorporate FHIR Data into Context Buffer
    # Normalize FHIR data into descriptive text for the NLP engine
    # In a real system, we'd also store FHIR entities directly
    if fhir_payload:
        fhir_summary = _summarize_fhir_data(fhir_payload)
        unified_context_buffer = fhir_summary + "\n\n" + unified_context_buffer

    # 4. Clinical NLP Extraction (NER, Relations, Sections)
    nlp_results = nlp_pipeline.process_text(unified_context_buffer)
    entities: List[ClinicalEntity] = nlp_results["entities"]
    
    # 5. Medical Concept Normalization (Linking to ICD-10, CPT)
    normalized_codes = {"ICD-10": [], "CPT": []}
    for entity in entities:
        if entity.entity_type in ["DIAGNOSIS", "SYMPTOM", "CONDITION", "PROBLEM"]:
            matches = concept_linker.map_to_standard_code(entity.name, top_k=2)
            if matches:
                entity.code = matches[0]["code"]
                entity.system = matches[0]["system"]
                normalized_codes["ICD-10"].extend(matches)
        
        elif entity.entity_type in ["PROCEDURE", "TREATMENT"]:
            matches = concept_linker.map_to_standard_code(entity.name, top_k=2)
            if matches:
              entity.code = matches[0]["code"]
              entity.system = matches[0]["system"]
              normalized_codes["CPT"].extend(matches)

    # 6. Medical Necessity Evaluation
    necessity_response = necessity_engine.compute_necessity_score(entities, unified_context_buffer)

    # 7. Care-First Escalation & Prioritization
    risk_assessment = prioritization_module.assess_risk(entities, unified_context_buffer)
    # Ensure priority from request is factored in if higher
    if priority > risk_assessment.priority:
        risk_assessment.priority = priority

    # 8. Output Serialization
    avg_ocr_conf: Optional[float] = sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else None
    
    # Truncate context buffer for output
    trunc_buffer: str = str(unified_context_buffer)
    if len(trunc_buffer) > 1000:
        trunc_buffer = trunc_buffer[:1000] + "..."

    # Extract Patient ID safely
    patient_id: str = "unknown"
    subject = fhir_payload.get("subject")
    if isinstance(subject, dict):
        patient_id = subject.get("reference", "unknown")
    elif isinstance(subject, str):
        patient_id = subject

    output = ClinicalProcessOutput(
        request_id=request_id,
        patient_id=patient_id,
        extracted_entities=entities,
        normalized_codes=normalized_codes,
        medical_necessity=necessity_response,
        risk_assessment=risk_assessment,
        raw_context_buffer=trunc_buffer,
        ocr_confidence=avg_ocr_conf,
        quality_metrics={
            "entity_count": len(entities),
            "doc_processing_summary": f"Processed {len(file_paths)} files"
        }
    )

    return output

def _summarize_fhir_data(fhir_payload: Dict[str, Any]) -> str:
    """
    Utility to map structured FHIR data to a summary string for clinical context.
    """
    summary = ["Patient Clinical Profile (FHIR):"]
    
    # Conditions
    conditions = fhir_payload.get("conditions", [])
    if conditions:
        summary.append("- Active Conditions: " + ", ".join([c.get("code", {}).get("text", "unknown") for c in conditions]))
    
    # Observations (Vitals, etc)
    observations = fhir_payload.get("observations", [])
    if observations:
        summary.append("- Recent Observations: " + ", ".join([
            f"{o.get('code', {}).get('text', 'unknown')}: {o.get('valueQuantity', {}).get('value', 'N/A')}" 
            for o in observations[:5]
        ]))
        
    return "\n".join(summary)
