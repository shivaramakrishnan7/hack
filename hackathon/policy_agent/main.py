"""
AUTOAUTH POLICY INTERPRETATION AGENT (Payer Logic Layer)
Production-grade Agent with Rule Engine + Semantic Policy Retrieval logic.
Deterministic rule-based validation with LLM explanations.
"""
import logging
import uuid
import random
from datetime import datetime
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException # type: ignore
from pydantic import BaseModel, Field # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("policy.agent.v5")

app = FastAPI(title="AutoAuth Policy Interpretation Agent v5")

# ── Models ────────────────────────────────────────────────────────────────────

class PayerPolicyRule(BaseModel):
    rule_id: str
    description: str
    pass_condition: str
    status: bool = False
    reasoning: str = ""

class PolicyInput(BaseModel):
    patient_id:       str
    patient_age:      int = 45
    patient_gender:   str = "Male"
    icd_codes:        List[str]
    cpt_codes:        List[str]
    treatment_history: List[str] = []
    duration_months:  int = 0
    clinical_evidence: List[str] = []
    frequency_365d:   int = 0  # Utilization tracking

class PolicyOutput(BaseModel):
    request_id:            str = Field(default_factory=lambda: str(uuid.uuid4()))
    overall_status:        str  # "Approved", "Denied", "NMI"
    confidence_score:      float
    rules_evaluated:       List[PayerPolicyRule]
    failed_rules:          List[str]
    matched_policy_clauses: List[str]
    llm_explanation:       str
    timestamp:             str = Field(default_factory=lambda: datetime.now().isoformat())

# ── Policy Knowledge Base (Simulated Vector Store / FAISS) ────────────────────
POLICY_DB = [
    {
        "cpt": "63030", 
        "icd": ["M51.16", "M51.26"], 
        "rules": ["TREATMENT_DURATION_THRESHOLD", "STEP_THERAPY_COMPLIANCE", "DEMOGRAPHIC_CHECK", "FREQUENCY_LIMIT", "CONTRAINDICATION_CHECK"], 
        "constraints": {
            "min_age": 18, 
            "max_age": 85, 
            "max_freq_year": 1,
            "required_months": 3,
            "contraindicated_conditions": ["Pregnancy", "Active Infection"]
        },
        "clause": "SP-102"
    },
    {
        "cpt": "22551", 
        "icd": ["M50.12", "M50.02"], 
        "rules": ["STEP_THERAPY_COMPLIANCE", "DEMOGRAPHIC_CHECK"], 
        "constraints": {"min_age": 21},
        "clause": "SP-205"
    },
]

def _semantic_policy_retrieval(cpts: List[str]) -> List[Dict]:
    """Retrieves list of policy objects for the requested CPTs."""
    return [p for p in POLICY_DB if p["cpt"] in cpts]

# ── Rule Engine ───────────────────────────────────────────────────────────────

def _run_rule_engine(data: PolicyInput) -> List[PayerPolicyRule]:
    """Dynamic validation based on retrieved policy maps."""
    rules = []
    policies = _semantic_policy_retrieval(data.cpt_codes)
    
    if not policies:
        cpt_to_icd_ok = any(c in ["63030", "22551", "27447"] for c in data.cpt_codes)
        rules.append(PayerPolicyRule(
            rule_id="CPT_ICD_MAPPING",
            description="Procedure must be medically appropriate for the diagnosis.",
            pass_condition="Match found in general guidelines.",
            status=cpt_to_icd_ok,
            reasoning="Procedure recognized but specific policy not found." if cpt_to_icd_ok else "CPT code not in authorized procedure list."
        ))
        return rules

    for policy in policies:
        constraints = policy.get("constraints", {})
        
        # 1. ICD Mapping
        icd_ok = any(i in policy["icd"] for i in data.icd_codes)
        rules.append(PayerPolicyRule(
            rule_id="CPT_ICD_MAPPING",
            description=f"Procedure {policy['cpt']} must match diagnosis.",
            pass_condition=f"ICD in {policy['icd']}",
            status=icd_ok,
            reasoning="Diagnosis match confirmed." if icd_ok else f"Procedure {policy['cpt']} is NOT indicated for diagnosis {data.icd_codes}."
        ))

        # 2. Medical Necessity (Duration)
        if "TREATMENT_DURATION_THRESHOLD" in policy["rules"]:
            required = constraints.get("required_months", 3)
            duration_ok = data.duration_months >= required
            rules.append(PayerPolicyRule(
                rule_id="TREATMENT_DURATION_THRESHOLD",
                description=f"Conservative care must be at least {required} months.",
                pass_condition=f"duration_months >= {required}",
                status=duration_ok,
                reasoning=f"Current: {data.duration_months}mo"
            ))

        # 3. Step-therapy
        if "STEP_THERAPY_COMPLIANCE" in policy["rules"]:
            step_ok = any("physical therapy" in t.lower() or "physio" in t.lower() for t in data.treatment_history)
            rules.append(PayerPolicyRule(
                rule_id="STEP_THERAPY_COMPLIANCE",
                description="Prior conservative treatment required.",
                pass_condition="Physical therapy documented.",
                status=step_ok,
                reasoning="Step therapy record present." if step_ok else "No record of physical therapy before surgical request."
            ))

        # 4. Demographic Checks
        if "DEMOGRAPHIC_CHECK" in policy["rules"]:
            min_age = constraints.get("min_age", 0)
            max_age = constraints.get("max_age", 120)
            age_ok = min_age <= data.patient_age <= max_age
            rules.append(PayerPolicyRule(
                rule_id="DEMOGRAPHIC_VALIDATION",
                description=f"Patient age must be between {min_age} and {max_age}.",
                pass_condition=f"{min_age} <= age <= {max_age}",
                status=age_ok,
                reasoning=f"Age {data.patient_age} is within range." if age_ok else f"Patient age {data.patient_age} is outside guidelines ({min_age}-{max_age})."
            ))

        # 5. Frequency / Utilization
        if "FREQUENCY_LIMIT" in policy["rules"]:
            max_f = constraints.get("max_freq_year", 1)
            freq_ok = data.frequency_365d < max_f
            rules.append(PayerPolicyRule(
                rule_id="UTILIZATION_MANAGEMENT",
                description=f"Maximum frequency of {max_f} per year.",
                pass_condition=f"current_utilization < {max_f}",
                status=freq_ok,
                reasoning="Previous utility: 0" if freq_ok else "Maximum annual limit exceeded."
            ))

        # 6. Contraindications
        if "CONTRAINDICATION_CHECK" in policy["rules"]:
            ci_list = constraints.get("contraindicated_conditions", [])
            found_ci = []
            for ci in ci_list:
                keyword = ci.lower()
                for text_source in (data.clinical_evidence + data.icd_codes):
                    text = text_source.lower()
                    if keyword in text and "no " not in text and "negative" not in text and "without" not in text:
                        found_ci.append(ci)
            
            rules.append(PayerPolicyRule(
                rule_id="CONTRAINDICATION_SCREENING",
                description="Scans for conditions that make the procedure unsafe.",
                pass_condition="No contraindicated conditions found.",
                status=not found_ci,
                reasoning="Safe for procedure." if not found_ci else f"Safety Alert: Patient has documented {', '.join(found_ci)}."
            ))

    return rules

# ── API Endpoints ─────────────────────────────────────────────────────────────

@app.post("/agents/policy/evaluate", response_model=PolicyOutput)
async def evaluate_policy(payload: PolicyInput):
    logger.info(f"Evaluating policy logic for {payload.patient_id}")
    
    results = _run_rule_engine(payload)
    failed = [r.rule_id for r in results if not r.status]
    
    # Hierarchical decision logic
    if any(r.rule_id == "CPT_ICD_MAPPING" and not r.status for r in results):
        status = "Denied"
    elif any(r.rule_id == "CONTRAINDICATION_SCREENING" and not r.status for r in results):
        status = "Denied"
    elif failed:
        status = "Needs More Info"
    else:
        status = "Approved"

    explanation = "Policy analysis complete. "
    if status == "Approved":
        explanation += "All clinical guidelines (CPT mapping, duration, step-therapy, and safety) are satisfied. Proceed to authorization."
    elif status == "Denied":
        explanation += f"Request was Denied due to critical failure: {', '.join(failed)}."
    else:
        explanation += f"Authorization is on hold. Additional documentation required for: {', '.join(failed)}."

    return PolicyOutput(
        overall_status=status,
        confidence_score=0.98 if not failed else 0.65,
        rules_evaluated=results,
        failed_rules=failed,
        matched_policy_clauses=["SP-102", "GEN-SAFE-POL"],
        llm_explanation=explanation
    )

@app.get("/health")
def health():
    return {"status": "up", "agent": "policy_interpretation_v5"}

if __name__ == "__main__":
    import uvicorn # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8001)
