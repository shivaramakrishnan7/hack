from typing import List, Dict, Any, Optional
from ..core.schemas import EvidenceBlock, MedicalNecessityResponse, ClinicalEntity

class MedicalNecessityEngine:
    def __init__(self, use_llm: bool = False):
        self.use_llm = use_llm

    def compute_necessity_score(self, entities: List[ClinicalEntity], clinical_text: str) -> MedicalNecessityResponse:
        """
        Computes a necessity score based on extracted evidence.
        In a production system, this would involve complex reasoning or an LLM call.
        """
        # Rule-based validation: check for diagnosis, symptoms, and prior treatments
        evidence_blocks = []
        missing_evidence = []
        
        has_diagnosis = any(e.entity_type == "DIAGNOSIS" for e in entities)
        has_symptoms = any(e.entity_type == "SYMPTOM" for e in entities)
        has_prior_treatment = any(e.entity_type == "MEDICATION" for e in entities)
        
        # 1. Identify diagnosis support
        if has_diagnosis:
            diag = next(e for e in entities if e.entity_type == "DIAGNOSIS")
            evidence_blocks.append(EvidenceBlock(
                category="diagnosis_support",
                text=f"A definitive diagnosis of {diag.name} was established in the clinical record.",
                source_reference=diag.evidence,
                importance_score=0.9
            ))
        else:
            missing_evidence.append("A primary diagnosis was not explicitly stated.")

        # 2. Identify severity proof
        if has_symptoms:
            symptom = next(e for e in entities if e.entity_type == "SYMPTOM")
            evidence_blocks.append(EvidenceBlock(
                category="severity_proof",
                text=f"The patient presents with {symptom.name}, indicating clinical severity.",
                source_reference=symptom.evidence,
                importance_score=0.7
            ))
        else:
            missing_evidence.append("Objective severity indicators were not found.")

        # 3. Identify prior treatment failure (step-therapy)
        if has_prior_treatment:
            med = next(e for e in entities if e.entity_type == "MEDICATION")
            evidence_blocks.append(EvidenceBlock(
                category="step_therapy_compliance",
                text=f"Prior usage of {med.name} was noted.",
                source_reference=med.evidence,
                importance_score=0.8
            ))
        else:
            missing_evidence.append("Previous step-therapy failures were not documented.")

        # Calculate a simple score (0.0 to 1.0)
        score = 0
        if has_diagnosis: score += 0.4
        if has_symptoms: score += 0.3
        if has_prior_treatment: score += 0.3
        
        # In a real system, LLM reasoning would synthesize this:
        # e.g., using GPT-4 with a medical prior-authorization prompt.
        summary = self._generate_justification_summary(score, evidence_blocks)
        
        return MedicalNecessityResponse(
            necessity_score=float(score),
            justification_summary=summary,
            supporting_evidence=evidence_blocks,
            missing_evidence=missing_evidence
        )

    def _generate_justification_summary(self, score: float, evidence: List[EvidenceBlock]) -> str:
        """
        Generate a human-readable justification summary.
        In production, this could be an LLM-generated summary.
        """
        if score > 0.7:
            return "Medical necessity is highly supported based on clear diagnosis and documented severity."
        elif score > 0.4:
            return "Medical necessity is partially supported; further documentation of prior treatments or severity may be required."
        else:
            return "Insufficient evidence to support medical necessity based on the provided clinical data."
