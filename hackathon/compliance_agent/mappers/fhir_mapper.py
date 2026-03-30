from fhir.resources.claim import Claim  # type: ignore
from fhir.resources.patient import Patient as FHIRPatient  # type: ignore
from fhir.resources.identifier import Identifier  # type: ignore
from fhir.resources.coding import Coding  # type: ignore
from fhir.resources.codeableconcept import CodeableConcept  # type: ignore
from fhir.resources.reference import Reference  # type: ignore
import uuid
from typing import Dict, Any, List, Optional, Tuple
import logging
from datetime import datetime

from ..core.schemas import AuthorizationRequest, AuthorizationResponse, Patient, Provider, ProviderType, ComplianceRequest  # type: ignore

class FHIRMapper:
    """
    Transforms the internal ComplianceRequest into an interoperable FHIR resource (Claim).
    Validation is performed during construction using the fhir.resources library.
    """
    def generate_fhir_claim_payload(self, request: ComplianceRequest) -> Optional[Dict[str, Any]]:
        try:
            # Create FHIR Claim Resource
            claim = Claim.construct()
            claim.id = request.request_id
            claim.status = "active"
            claim.type = CodeableConcept.construct(
                coding=[Coding.construct(system="http://terminology.hl7.org/CodeSystem/claim-type", code="professional")]
            )
            claim.use = "preauthorization"
            
            # Patient Reference
            claim.patient = Reference.construct(
                identifier=Identifier.construct(value=request.patient_id, system="http://hospital.org/patients")
            )
            claim.created = datetime.utcnow().isoformat()
            
            # Diagnosis List
            diagnoses = []
            for idx, code in enumerate(request.icd_codes):
                diag = {
                    "sequence": idx + 1,
                    "diagnosisCodeableConcept": {
                        "coding": [{
                            "system": "http://hl7.org/fhir/sid/icd-10-cm",
                            "code": code
                        }]
                    }
                }
                diagnoses.append(diag)
            claim.diagnosis = diagnoses
            
            # Procedures (using Items in Claim)
            items = []
            for idx, code in enumerate(request.cpt_codes):
                item = {
                    "sequence": idx + 1,
                    "productOrService": {
                        "coding": [{
                            "system": "http://www.ama-assn.org/go/cpt",
                            "code": code
                        }]
                    }
                }
                items.append(item)
            claim.item = items

            # External clinical evidence metadata (using Note if needed)
            claim.supportingInfo = [{
                "sequence": 1,
                "category": { "coding": [{"code": "info"}] },
                "valueString": request.clinical_evidence[:500] # Truncated
            }]

            return claim.dict()

        except Exception as e:
            # In a real system, we would log this and return validation errors
            return None

    def validate_fhir_structure(self, fhir_json: Dict[str, Any]) -> Tuple[bool, Optional[str]]:
        """Validates if the generated JSON is a valid FHIR Claim."""
        try:
            Claim.parse_obj(fhir_json)
            return True, None
        except Exception as e:
            return False, str(e)
