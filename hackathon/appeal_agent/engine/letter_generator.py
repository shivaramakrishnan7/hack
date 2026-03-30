import logging
from typing import List, Dict, Any, Optional
import uuid
from datetime import datetime
from ..core.schemas import AppealCase, ExtractedDenialReason, EvidenceGap 

logger = logging.getLogger(__name__)

class AppealLetterGenerator:
    """
    LLM-powered agent to produce medical-grade appeal letters.
    Orchestrates the Denial Context + Policy Clauses + Clinical Gaps.
    """
    def generate_letter(self, case: AppealCase, clauses: List[Dict[str, str]]) -> str:
        # 1. Start with the professional header
        header = self._get_medical_header(case.payer_id, case.request_id)
        
        # 2. Denial Reference and Subject
        subject = self._get_subject_line(case.denial_details, case.request_id)
        
        # 3. Clinical Justification and Policy Alignment (Logical synthesis)
        body = self._get_appeal_body(case, clauses)
        
        # 4. Professional Closing
        footer = self._get_medical_footer()
        
        return f"{header}\n\n{subject}\n\n{body}\n\n{footer}"

    def _get_medical_header(self, payer: str, req_id: str) -> str:
        return f"""
        DATE: {datetime.now().strftime('%B %d, %Y')}
        PAYER: {payer.upper()}
        RE: APPEAL OF PRIOR AUTHORIZATION DENIAL
        REFERENCE ID: {req_id}
        """.strip()

    def _get_subject_line(self, denial: ExtractedDenialReason, req_id: str) -> str:
        return f"SUBJECT: Administrative Appeal for Prior Authorization Denied under {denial.category.value} ({denial.code})"

    def _get_appeal_body(self, case: AppealCase, clauses: List[Dict[str, str]]) -> str:
        # LLM Synthesis Simulation
        denial_reason = case.denial_details.description
        gap_summary = "\n- ".join([f"{g.requirement}: {g.clinical_point_of_failure}" for g in case.gaps_identified])
        policy_context = "\n- ".join([c.get("text", "") for c in clauses])

        return f"""
        Dear Medical Director,

        I am writing on behalf of my patient to appeal the denial of coverage for the requested medical procedure. 
        The denial reason provided was "{denial_reason}".

        Upon thorough review of your clinical policy (Reference: {clauses[0].get('clause_id', 'N/A')}), we note the following requirement:
        "{policy_context}"

        We believe that the clinical documentation previously submitted, when synthesized with the additional evidence we are now providing, 
        clearly demonstrates that the medical necessity criteria have been satisfied. Specifically, we have identified the following points:

        - {gap_summary}

        We respectfully request a secondary clinician review of this case, taking into account the nuanced clinical presentation and the adherence to established evidence-based guidelines.

        Thank you for your prompt reconsideration of this medically necessary request.
        """.strip()

    def _get_medical_footer(self) -> str:
        return "Sincerely,\n\n[Physician Name, MD / Automated Clinical Review System]\n[Provider NPI]"
