from typing import List, Dict, Any, Optional
from ..core.schemas import PriorityLevel, RiskAssessment, ClinicalEntity

class PrioritizationModule:
    """
    Care-First Escalation and Prioritization Module for the Clinical Agent.
    """
    def __init__(self, use_ml: bool = False):
        self.use_ml = use_ml
        # Critical keywords and indicators
        self.critical_indicators = [
            "stroke", "cardiac arrest", "respiratory distress", "sepsis", 
            "myocardial infarction", "unconscious", "hemorrhage",
            "stat", "immediate", "life-threatening"
        ]

    def assess_risk(self, entities: List[ClinicalEntity], clinical_text: str) -> RiskAssessment:
        """
        Analyzes clinical signals to determine priority and escalation.
        """
        priority = PriorityLevel.ROUTINE
        escalation_flags = []
        risk_score = 0.0
        clinical_signals = []

        # 1. Rule-based: check for critical keywords
        found_critical = [word for word in self.critical_indicators if word in clinical_text.lower()]
        if found_critical:
            priority = PriorityLevel.CRITICAL
            escalation_flags.append(f"Critical keywords found: {', '.join(found_critical)}")
            risk_score += 0.9
            clinical_signals.append({"source": "keywords", "matches": found_critical})

        # 2. Analyze severity indicators in entities
        severity_entities = [e for e in entities if e.entity_type == "SEVERITY" or 
                            "severe" in e.name.lower() or "critical" in e.name.lower()]
        if severity_entities:
            if priority != PriorityLevel.CRITICAL:
                priority = PriorityLevel.URGENT
            escalation_flags.append("High-severity clinical entities detected.")
            risk_score += 0.5
            clinical_signals.append({"source": "entities", "severity_entities": [e.name for e in severity_entities]})

        # 3. ICD-10 Risk categories (simplified)
        # In production, we'd map codes to HCC (Hierarchical Condition Category)
        hcc_codes = ["I10", "E11.9"] # Just placeholders
        # ... logic to check ICD codes for risk

        # Final risk score capping (0 to 1.0)
        risk_score = min(1.0, risk_score)
        
        # If risk score is very high, must be emergency/critical
        if risk_score > 0.8:
            priority = PriorityLevel.CRITICAL
        elif risk_score > 0.5:
            priority = PriorityLevel.EMERGENCY
        elif risk_score > 0.3:
            priority = PriorityLevel.URGENT

        return RiskAssessment(
            priority=priority,
            escalation_flags=escalation_flags,
            risk_score=risk_score,
            clinical_signals=clinical_signals
        )
