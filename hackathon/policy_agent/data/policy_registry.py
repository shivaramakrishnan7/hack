from typing import List, Dict, Any, Optional
from ..core.schemas import PatientClinicalInput, PolicyRule, RuleCategory, ValidationResult, ComplianceStatus  # type: ignore

class PolicyRegistry:
    """
    Simulates the repository containing structured JSON rules for different payers.
    """
    @staticmethod
    def get_all_rules() -> List[PolicyRule]:
        """Returns a static list of predefined policy rules for demonstration."""
        rules = [
            # Knee Arthroscopy rules (CPT 29881)
            PolicyRule(
                rule_id="POL-001",
                category=RuleCategory.CPT_ICD_MAPPING,
                cpt_code="29881",
                allowed_icd=["M23.22", "M23.25", "M23.32", "M23.35"],
                description="Procedure 29881 (Knee Arthroscopy) must be mapped to specific internal derangement of knee ICD-10 codes."
            ),
            PolicyRule(
                rule_id="POL-002",
                category=RuleCategory.MEDICAL_NECESSITY,
                cpt_code="29881",
                min_duration_days=90,
                description="Medical necessity for 29881 requires symptoms persisting for at least 3 months (90 days)."
            ),
            PolicyRule(
                rule_id="POL-003",
                category=RuleCategory.STEP_THERAPY,
                cpt_code="29881",
                required_prior_treatments=["Physical Therapy", "NSAIDs"],
                description="Step-therapy (at least 6 weeks of physical therapy and anti-inflammatory therapy) must be attempted before 29881."
            ),
            PolicyRule(
                rule_id="POL-004",
                category=RuleCategory.CONTRAINDICATION,
                cpt_code="29881",
                contraindicated_conditions=["M00.9"], # Pyogenic arthritis
                description="Active infection (Pyogenic arthritis M00.9) is a contraindication for elective knee arthroscopy."
            ),
            # MRI Lumbar Spine rules (CPT 72148)
            PolicyRule(
                rule_id="POL-005",
                category=RuleCategory.MEDICAL_NECESSITY,
                cpt_code="72148",
                min_duration_days=42, # 6 weeks
                description="MRI Lumbar Spine (72148) requires low back pain for at least 6 weeks unless red flags present."
            ),
            PolicyRule(
                rule_id="POL-006",
                category=RuleCategory.DEMOGRAPHIC,
                cpt_code="72148",
                age_range=(18, 99),
                description="Routine MRI Lumbar Spine (72148) policy applies only to adult patients aged 18+."
            )
        ]
        return rules
