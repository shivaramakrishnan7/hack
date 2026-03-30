import logging
from typing import Dict, Any, List, Optional
import re
from ..core.schemas import ExtractedDenialReason, DenialCategory 

logger = logging.getLogger(__name__)

class DenialReasonExtractor:
    """
    NLP service to parse unstructured payer rejection messages.
    Uses keyword classification and pattern matching.
    """
    def __init__(self):
        # In a real system, this would load a HuggingFace Transformer model
        self.keywords = {
            DenialCategory.MEDICAL_NECESSITY: ["medical necessity", "not indicated", "experimental", "criteria not met"],
            DenialCategory.INCOMPLETE_DOCUMENTATION: ["missing", "insufficient", "provide records", "incomplete"],
            DenialCategory.STEP_THERAPY_FAILURE: ["step therapy", "prior trial", "alternative medication", "first-line"],
            DenialCategory.PLAN_EXCLUSION: ["not a covered benefit", "exclusion", "non-covered"],
        }

    def process(self, denial_text: str, payer_code: str) -> ExtractedDenialReason:
        """Parses the rejection text to find the core category and missing elements."""
        lower_text = denial_text.lower()
        
        # 1. Classification
        category = DenialCategory.ADMINISTRATIVE
        max_hits = 0
        for cat, kw_list in self.keywords.items():
            hits = sum(1 for kw in kw_list if kw in lower_text)
            if hits > max_hits:
                max_hits = hits
                category = cat
        
        # 2. Detail Extraction (Missing elements)
        missing = []
        if "missing" in lower_text or "provide" in lower_text:
            # Simple regex search for common elements like 'notes', 'labs', 'images'
            potential_elements = ["clinical notes", "laboratory results", "mri", "x-ray", "treatment history", "failure of conservative therapy"]
            for element in potential_elements:
                if element in lower_text:
                    missing.append(element)
        
        return ExtractedDenialReason(
            category=category,
            code=payer_code,
            description=denial_text,
            missing_elements=missing,
            confidence_score=0.85 if max_hits > 0 else 0.5
        )
