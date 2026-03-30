import spacy
from typing import List, Tuple, Dict, Any, Optional
import os

class EmergencyDetector:
    """
    NLP module for the Risk Agent that scans clinical evidence for critical emergency indicators.
    """
    EMERGENCY_KEYWORDS = {
        "Stoke": ["stroke", "CVA", "hemiplegia", "aphasia"],
        "Cardiac": ["cardiac arrest", "myocardial infarction", "chest pain", "angina"],
        "Trauma": ["hemorrhage", "multiple fracture", "emergency", "acute trauma"],
        "Respiratory": ["respiratory distress", "hypoxia", "acute asthma"]
    }

    def __init__(self, model_name: str = "en_core_sci_scibert"):
        try:
            # We would use the pre-installed clinical model here
            self.nlp = spacy.load(model_name)
        except Exception as e:
            # Fallback for demonstration if model is not present
            self.nlp = spacy.blank("en")

    def detect_emergency(self, clinical_text: str) -> Tuple[bool, List[str]]:
        """
        Scans symptoms and evidence for life-threatening indicators.
        In production, this would use specialized entity extraction or transformer-based classification.
        """
        doc = self.nlp(clinical_text.lower())
        found_indicators = []
        
        # Simple phrase matching for demonstration (would use actual NER in production)
        text = doc.text
        for category, keywords in self.EMERGENCY_KEYWORDS.items():
            for kw in keywords:
                if kw in text:
                    found_indicators.append(f"{category}: {kw}")
        
        # Deduplicate
        found_indicators = list(set(found_indicators))
        is_emergency = len(found_indicators) > 0
        
        return is_emergency, found_indicators
