import faiss  # type: ignore
import numpy as np  # type: ignore
from sentence_transformers import SentenceTransformer  # type: ignore
from typing import List, Dict, Any, Optional
from ..core.schemas import PolicyRule, RuleCategory  # type: ignore

class PolicyRetriever:
    """
    Retrieval-Augmented Generation (RAG) module for retrieving relevant payer policy rules 
    based on semantic context from the clinical input.
    """
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model = SentenceTransformer(model_name)
        self.index: Any = None
        self.rules_metadata: List[PolicyRule] = [] # List of PolicyRule objects

    def build_index(self, all_rules: List[PolicyRule]):
        """Builds a FAISS index based on rule descriptions and contexts."""
        self.rules_metadata = all_rules
        descriptions = [f"{rule.cpt_code or ''} {rule.description}" for rule in all_rules]
        embeddings = self.model.encode(descriptions).astype('float32')
        
        dimension = embeddings.shape[1]
        self.index = faiss.IndexFlatL2(dimension)
        if self.index is not None:
            self.index.add(embeddings)

    def retrieve_relevant_rules(self, query_text: str, top_k: int = 5) -> List[PolicyRule]:
        """Retrieves rules that are semantically similar to the provided clinical context."""
        if self.index is None:
            return []
            
        embedding = self.model.encode([query_text]).astype('float32')
        # indices = self.index.search(embedding, top_k)[1]
        search_result = self.index.search(embedding, top_k)
        if not search_result:
            return []
        
        indices = search_result[1]
        relevant_rules = []
        for idx in indices[0]:
            if 0 <= idx < len(self.rules_metadata):
                relevant_rules.append(self.rules_metadata[idx])
        
        return relevant_rules

    def search_by_cpt(self, cpt_codes: List[str]) -> List[PolicyRule]:
        """Filters the stored policy rules by provided CPT codes (deterministic search)."""
        return [rule for rule in self.rules_metadata if rule.cpt_code in cpt_codes]
