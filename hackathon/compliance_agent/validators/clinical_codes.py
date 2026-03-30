import re
from typing import List, Optional, Tuple, Dict
from ..core.schemas import ValidationError, ErrorSeverity  # type: ignore

class ClinicalCodesValidator:
    """
    Validates the structural correctness and presence of ICD-10 and CPT codes.
    """
    # Regex for ICD-10 CMS pattern: A-Z 0-9 . optional 0-9
    ICD10_REGEX = re.compile(r'^[A-TV-Z][0-9][0-9AB]\.?[0-9A-TV-Z]{0,4}$', re.IGNORECASE)
    # Regex for CPT: 5-digit numeric or 4-digit + alphanumeric (for Category II/III)
    CPT_REGEX = re.compile(r'^[0-9]{5}$|^[0-9]{4}[A-Z]$', re.IGNORECASE)

    # Simplified lookup tables for demonstration
    VALID_ICD_REGISTRY = ["M54.5", "M23.22", "M23.25", "M51.26", "I10", "E11.9"]
    VALID_CPT_REGISTRY = ["72148", "29881", "99213", "99214"]

    def validate_icd(self, codes: List[str]) -> List[ValidationError]:
        errors = []
        for code in codes:
            # 1. format check
            if not self.ICD10_REGEX.match(code):
                errors.append(ValidationError(field="icd_codes", message=f"ICD-10 code {code} has invalid format.", severity=ErrorSeverity.ERROR, code="ICD_FORMAT_ERR"))
            # 2. lookup registry check
            elif code not in self.VALID_ICD_REGISTRY:
                errors.append(ValidationError(field="icd_codes", message=f"ICD-10 code {code} not found in valid registry.", severity=ErrorSeverity.WARNING, code="ICD_NOT_FOUND"))
        return errors

    def validate_cpt(self, codes: List[str]) -> List[ValidationError]:
        errors = []
        for code in codes:
            # 1. format check
            if not self.CPT_REGEX.match(code):
                errors.append(ValidationError(field="cpt_codes", message=f"CPT code {code} has invalid format.", severity=ErrorSeverity.ERROR, code="CPT_FORMAT_ERR"))
            # 2. lookup registry check
            elif code not in self.VALID_CPT_REGISTRY:
                errors.append(ValidationError(field="cpt_codes", message=f"CPT code {code} not recognized in standard CPT-2024 repository.", severity=ErrorSeverity.ERROR, code="CPT_UNKNOWN"))
        return errors
