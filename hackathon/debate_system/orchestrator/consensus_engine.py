from typing import List, Dict, Any, Tuple
from ..core.schemas import FinalConsensusOutput, SubmissionStatus, Conflict, DebateRound, ConflictSeverity

class ConsensusEngine:
    """
    Final decision aggregator and consensus-based status determination.
    """
    def compute_consensus(self, agent_outputs: Dict[str, Any], final_conflicts: List[Conflict]) -> Tuple[SubmissionStatus, float, List[str]]:
        """
        Calculates final readiness status and overall confidence.
        """
        # 1. Scoring Logic
        # Clinical necessity (0 to 1)
        necessity = agent_outputs.get("clinical", {}).get("necessity_score", 0.0)
        
        # Policy passing rate
        policy_passed = agent_outputs.get("policy", {}).get("passed_count", 0)
        policy_total = policy_passed + agent_outputs.get("policy", {}).get("failed_count", 0)
        policy_rate = policy_passed / (policy_total + 1e-9)
        
        # Approval probability from Risk Agent
        risk_probability = agent_outputs.get("risk", {}).get("approval_probability", 0.0)
        
        # 2. Status Determination
        status = SubmissionStatus.READY
        confidence = (necessity * 0.4 + policy_rate * 0.4 + risk_probability * 0.2)
        
        # Critical Blocks (Hard Rules)
        is_compliant = agent_outputs.get("compliance", {}).get("status", "Valid")
        if is_compliant == "Invalid":
            status = SubmissionStatus.HOLD
        
        # Risk Adjustment
        if confidence < 0.6 or any(c.severity == ConflictSeverity.HIGH for c in final_conflicts):
             status = SubmissionStatus.NEEDS_IMPROVEMENT

        # 3. Emergency Fast-Track Bypass
        is_emergency = agent_outputs.get("risk", {}).get("is_emergency", False)
        if is_emergency:
            status = SubmissionStatus.FAST_TRACK
            confidence = 1.0

        # 4. Generate Recommendations
        recommendations = []
        if status == SubmissionStatus.NEEDS_IMPROVEMENT:
            recommendations.append("Enhance clinical evidence for 90-day persistence requirement.")
            recommendations.append("Verify CPT-to-ICD coding mapping.")
        if status == SubmissionStatus.HOLD:
            recommendations.append("submission has structural/FHIR validation errors.")
        if status == SubmissionStatus.READY:
            recommendations.append("Submission is structurally valid and meets most policy criteria.")

        return status, confidence, recommendations
