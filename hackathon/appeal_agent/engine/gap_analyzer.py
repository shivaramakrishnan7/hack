from typing import List, Dict, Any, Tuple
import logging
from ..core.schemas import EvidenceGap, ExtractedDenialReason, DenialCategory 

logger = logging.getLogger(__name__)

class EvidenceGapAnalyzer:
    """
    Compares the original submission context with the denial reason to find the exact logical gap.
    """
    def identify_gaps(self, denial: ExtractedDenialReason, clinical_input: Dict[str, Any]) -> List[EvidenceGap]:
        gaps = []

        # 1. Step Therapy Gap Analysis
        if denial.category == DenialCategory.STEP_THERAPY_FAILURE:
            # Check the clinical history of the patient
            history = clinical_input.get("treatment_history", [])
            # In a real system, we'd find the requested drug and check for required trials
            trials = [h.get("treatment") for h in history if h.get("status") == "completed"]
            if not trials:
                gaps.append(EvidenceGap(
                    requirement="Trial of conservative therapy (90 days)",
                    status="Missing",
                    clinical_point_of_failure="No documented trial of first-line alternatives in electronic medical record history.",
                    suggested_evidence_type="Physician treatment log / Physical therapy referral."
                ))

        # 2. Medical Necessity Gap Analysis
        if denial.category == DenialCategory.MEDICAL_NECESSITY:
            gaps.append(EvidenceGap(
                requirement="Clinical severity criteria",
                status="Insufficient",
                clinical_point_of_failure="Evidence of progress on moderate to severe pain over 3 months not clearly identified.",
                suggested_evidence_type="Pain score tracking / Clinical observation notes."
            ))

        return gaps

class PolicyClauseMapper:
    """
    Semantic retrieval and alignment of payer guidelines (Mock RAG).
    """
    def map_policy(self, denial: ExtractedDenialReason, gaps: List[EvidenceGap]) -> List[Dict[str, str]]:
        # In a real system, this would use FAISS/Pinecone semantic search on guidelines
        logger.info(f"Retrieving policy clauses for Rejection Code: {denial.code}...")
        
        # Simulated RAG output
        return [
            {
                "clause_id": "BC-PA-990-2",
                "text": "Medical necessity for this procedure requires documentation of failure of 6 weeks of conservative therapy Including physical therapy and lifestyle modification.",
                "relevance": "Direct policy requirement mismatch identified."
            }
        ]
