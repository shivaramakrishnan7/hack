from typing import List, Dict, Any, Optional
from ..core.schemas import ValidationResult, ComplianceStatus, PatientClinicalInput 

class LLMReasoningLayerSubstitue:
    """
    Simulates the LLM reasoning layer to explain policy decisions.
    In production, this would call OpenAI/Gemini to synthesize an explanation.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key

    def generate_detailed_explanation(
        self, 
        patient: PatientClinicalInput, 
        passed: List[ValidationResult], 
        failed: List[ValidationResult],
        status: ComplianceStatus
    ) -> str:
        """
        Generates a human-readable explanation synthesizing the deterministic results.
        """
        explanation = f"Patient clinical request evaluation resulted in status: **{status.value}**.\n\n"
        
        if failed:
            explanation += "The following prior-authorization criteria were NOT met:\n"
            for fail in failed:
                explanation += f"- **{fail.category.value} ({fail.rule_id})**: {fail.reasoning}\n"
        
        if passed:
            explanation += "\nThe following criteria were successfully validated:\n"
            for pass_res in passed:
                explanation += f"- **{pass_res.category.value}**: {pass_res.reasoning}\n"
        
        explanation += f"\n**Summary Assessment**: The evaluation for procedure {patient.cpt_codes} against the matched policy clauses shows deficiencies in {len(failed)} key metrics. "
        if status == ComplianceStatus.REJECTED:
            explanation += "Authorization is denied based on non-compliance with step-therapy and medical necessity duration standards."
        elif status == ComplianceStatus.NEEDS_MORE_INFO:
            explanation += "Further documentation is requested to clarify symptoms or duration."
        else:
            explanation += "Authorization is supported."

        return explanation
