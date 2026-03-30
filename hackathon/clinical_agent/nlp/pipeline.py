import medspacy
from medspacy.visualization import visualize_ent
from medspacy.section_detection import Sectionizer
from medspacy.context import ConText
import spacy
from typing import List, Dict, Any
from ..core.schemas import ClinicalEntity

class ClinicalNLP:
    def __init__(self, model_name: str = "en_core_sci_sm"):
        """
        Initializes the Clinical NLP pipeline with medspacy and scispacy components.
        """
        try:
            self.nlp = medspacy.load(model_name)
        except Exception:
            # Fallback if medspacy model not installed
            print(f"Model {model_name} not found, using base spaCy model for now.")
            self.nlp = spacy.blank("en")
            self.nlp.add_pipe("medspacy_sectionizer")
            self.nlp.add_pipe("medspacy_context")

    def process_text(self, text: str) -> Dict[str, Any]:
        """
        Processes text through the full medspacy pipeline.
        Extracts entities, sections, and contextual information (e.g., negation).
        """
        doc = self.nlp(text)
        
        # 1. Extract Entities
        entities = []
        for ent in doc.ents:
            # Use ConText to detect if entity is negated
            is_negated = ent._.is_negated
            is_historical = ent._.is_historical
            is_hypothetical = ent._.is_hypothetical
            
            entities.append(ClinicalEntity(
                entity_type=ent.label_,
                name=ent.text,
                confidence=1.0,  # Medspacy usually doesn't provide confidence in a simple way
                evidence=ent.sent.text,
                metadata={
                    "is_negated": is_negated,
                    "is_historical": is_historical,
                    "is_hypothetical": is_hypothetical,
                    "start": ent.start_char,
                    "end": ent.end_char
                }
            ))

        # 2. Extract Sections
        sections = []
        if hasattr(doc._, "sections"):
          for section in doc._.sections:
              sections.append({
                  "category": section.category,
                  "title": section.title_text if section.title_span else None,
                  "text": section.body_text
              })

        return {
            "entities": entities,
            "sections": sections,
            "doc": doc
        }

    def infer_illness_duration(self, text: str) -> str:
        """
        Simple temporal reasoning to calculate illness duration from text.
        (Conceptual placeholder for more complex temporal reasoning)
        """
        # In a real scenario, we'd use regular expressions or a specialized model.
        return "Not determined"
