from typing import List, Dict, Any, Tuple
import uuid
from ..core.schemas import Conflict, ConflictSeverity

class ConflictDetectionEngine:
    """
    Identifies inconsistencies across Clinical, Policy, Compliance, and Risk agents.
    """
    def detect_conflicts(self, agent_outputs: Dict[str, Any], initial_input: Dict[str, Any]) -> List[Conflict]:
        conflicts = []

        # 1. Duration Conflict (Clinical vs Policy)
        # Clinical might say chronic pain for 2 weeks, but Policy requires 6 weeks
        illness_duration = initial_input.get("illness_duration_days", 0)
        policy_status = agent_outputs.get("policy", {}).get("overall_status", "")
        clinical_justification = agent_outputs.get("clinical", {}).get("justification", "").lower()
        
        if illness_duration < 42 and policy_status == "Approved":
            # This is a conflict: request is too early but policy was marked approved?
            conflicts.append(Conflict(
                conflict_id=f"CON-{uuid.uuid4().hex[:4]}",
                conflict_type="Duration Mismatch",
                involved_agents=["clinical", "policy"],
                severity=ConflictSeverity.HIGH,
                description=f"Initial clinical input indicates only {illness_duration} days of symptoms, but Policy Agent marked as passing duration criteria (requires 42+ days).",
                recommended_resolution="Recalculate policy duration criteria."
            ))

        # 2. Risk vs Validation Conflict
        risk_level = agent_outputs.get("risk", {}).get("risk_level", "Low")
        policy_fail_count = agent_outputs.get("policy", {}).get("failed_count", 0)
        
        if risk_level == "Low" and policy_fail_count > 0:
            conflicts.append(Conflict(
                conflict_id=f"CON-{uuid.uuid4().hex[:4]}",
                conflict_type="Confidence Paradox",
                involved_agents=["risk", "policy"],
                severity=ConflictSeverity.MEDIUM,
                description=f"Risk Agent predicted High Probability of Approval, but Policy Agent identified {policy_fail_count} failed policy rules.",
                recommended_resolution="Risk model needs adjustment for specific policy failures."
            ))

        # 3. Compliance vs Clinical Coverage
        is_compliant = agent_outputs.get("compliance", {}).get("status", "Valid")
        entities = agent_outputs.get("clinical", {}).get("entities", [])
        
        if is_compliant == "Valid" and not entities:
            conflicts.append(Conflict(
                conflict_id=f"CON-{uuid.uuid4().hex[:4]}",
                conflict_type="Clinical/Compliance Discrepancy",
                involved_agents=["clinical", "compliance"],
                severity=ConflictSeverity.LOW,
                description="Compliance Agent marked submission as structurally valid, but Clinical Agent failed to extract core medical entities.",
                recommended_resolution="Ensure required clinical identifiers are present for structural validity."
            ))

        return conflicts
