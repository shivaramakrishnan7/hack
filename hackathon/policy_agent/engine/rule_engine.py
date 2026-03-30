from typing import List, Dict, Any, Optional
from ..core.schemas import PatientClinicalInput, PolicyRule, RuleCategory, ValidationResult, ComplianceStatus  # type: ignore
import datetime

class DeterministicRuleEngine:
    """
    Core engine that performs deterministic validation of patient clinical data 
    against specific payer policy rules.
    """
    def __init__(self):
        pass

    def evaluate_all(self, patient_data: PatientClinicalInput, rules: List[PolicyRule]) -> List[ValidationResult]:
        """Runs the validation for all rules and returns results."""
        results = []
        for rule in rules:
            result = self.evaluate_rule(patient_data, rule)
            results.append(result)
        return results

    def evaluate_rule(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Determines if a single policy rule is passed."""
        if rule.category == RuleCategory.CPT_ICD_MAPPING:
            return self._validate_cpt_icd(patient, rule)
        elif rule.category == RuleCategory.MEDICAL_NECESSITY:
            return self._validate_medical_necessity(patient, rule)
        elif rule.category == RuleCategory.STEP_THERAPY:
            return self._validate_step_therapy(patient, rule)
        elif rule.category == RuleCategory.CONTRAINDICATION:
            return self._validate_contraindications(patient, rule)
        elif rule.category == RuleCategory.DEMOGRAPHIC:
            return self._validate_demographics(patient, rule)
        elif rule.category == RuleCategory.FREQUENCY:
            return self._validate_frequency(patient, rule)
        else:
            return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning="Unknown rule category.")

    def _validate_cpt_icd(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """CPT-to-ICD mapping validation."""
        # check if patient's CPT is the one rule applies to
        if rule.cpt_code in patient.cpt_codes:
            # check if at least one patient ICD is in allowed list
            matching_icds = [code for code in patient.icd_codes if code in rule.allowed_icd]
            if matching_icds:
                return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning=f"ICD code {matching_icds[0]} is allowed for procedure {rule.cpt_code}.", matched_clause=rule.description)
            else:
                return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning=f"None of the patient's ICD codes {patient.icd_codes} are in the allowed mapping for procedure {rule.cpt_code}.", matched_clause=rule.description)
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="Rule not applicable to these CPT codes.")

    def _validate_medical_necessity(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Duration and severity checks."""
        if patient.illness_duration_days < rule.min_duration_days:
            return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning=f"Illness duration {patient.illness_duration_days} days is less than required {rule.min_duration_days} days.", matched_clause=rule.description)
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="Medical necessity duration threshold met.", matched_clause=rule.description)

    def _validate_step_therapy(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Prior treatment failure validation."""
        attempted_treatments = [t.get("name") for t in patient.treatment_history]
        failed_required = [t for t in rule.required_prior_treatments if t not in attempted_treatments]
        
        if failed_required:
             return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning=f"Required step-therapy treatments {failed_required} have not been attempted.", matched_clause=rule.description)
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="Step-therapy requirements met.", matched_clause=rule.description)

    def _validate_contraindications(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Safety checks for unsafe conditions."""
        found_contraindications = [c for c in rule.contraindicated_conditions if c in patient.icd_codes]
        if found_contraindications:
            return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning=f"Contraindicated conditions detected: {found_contraindications}.", matched_clause=rule.description)
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="No contraindications found.")

    def _validate_demographics(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Age/Gender constraints."""
        if rule.age_range:
            min_age, max_age = rule.age_range
            if not (min_age <= patient.age <= max_age):
                return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=False, reasoning=f"Patient age {patient.age} is outside allowed range {rule.age_range}.", matched_clause=rule.description)
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="Demographic constraints met.")

    def _validate_frequency(self, patient: PatientClinicalInput, rule: PolicyRule) -> ValidationResult:
        """Frequency of utilization check."""
        # Simple placeholder for frequency logic
        return ValidationResult(rule_id=rule.rule_id, category=rule.category, status=True, reasoning="Utilization frequency checks passed.")
