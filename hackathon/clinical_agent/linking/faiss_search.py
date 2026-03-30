import os
import faiss
import numpy as np
from sentence_transformers import SentenceTransformer
from typing import List, Dict, Any, Optional

class MedicalConceptLinker:
    def __init__(self, model_name: str = "sentence-transformers/all-MiniLM-L6-v2", index_path: Optional[str] = None):
        """
        Initializes the FAISS-based concept linker with sentence embeddings.
        """
        self.model = SentenceTransformer(model_name)
        self.index = None
        self.concept_mapping = {}  # {idx: {"code": "...", "name": "...", "system": "..."}}

        if index_path and os.path.exists(index_path):
            self.load_index(index_path)
        else:
            # For demonstration, we'll create a dummy index
            self._create_dummy_index()

    def _create_dummy_index(self):
        """
        Creates a dummy FAISS index for demonstration purposes.
        In a production environment, this would contain millions of ICD-10 and CPT concepts.
        """
        # Sample Concepts: ICD-10 and CPT
        dummy_concepts = [
            {"code": "I10", "name": "Essential (primary) hypertension", "system": "ICD-10"},
            {"code": "E11.9", "name": "Type 2 diabetes mellitus without complications", "system": "ICD-10"},
            {"code": "M54.5", "name": "Low back pain", "system": "ICD-10"},
            {"code": "99213", "name": "Office or other outpatient visit for evaluation and management", "system": "CPT"},
            {"code": "71045", "name": "Radiologic examination, chest; single view", "system": "CPT"}
        ]
        
        self.concept_mapping = {i: c for i, c in enumerate(dummy_concepts)}
        names = [c["name"] for c in dummy_concepts]
        embeddings = self.model.encode(names).astype('float32')
        
        dimension = embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        self.index.add(embeddings)

    def load_index(self, path: str):
        """Loads FAISS index from disk."""
        self.index = faiss.read_index(path)
        # We would also need to load the concept_mapping JSON

    def map_to_standard_code(self, entity_name: str, top_k: int = 3) -> List[Dict[str, Any]]:
        """
        Maps an extracted clinical entity to the most similar standard code (ICD-10 or CPT).
        Returns a list of potential matches with confidence scores.
        """
        if not self.index:
            return []

        embedding = self.model.encode([entity_name]).astype('float32')
        distances, indices = self.index.search(embedding, top_k)
        
        matches = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx in self.concept_mapping:
                concept = self.concept_mapping[idx]
                # Convert L2 distance to a crude confidence score (1 / (1 + distance))
                confidence = 1.0 / (1.0 + dist)
                matches.append({
                    "code": concept["code"],
                    "name": concept["name"],
                    "system": concept["system"],
                    "confidence": float(confidence),
                    "original_term": entity_name
                })
        
        return matches

import os
