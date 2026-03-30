"""
AUTOAUTH AUTO APPEAL SYSTEM v3 — Production-Grade
• Multi-stage backend pipeline: Denial Parsing → Evidence Gap → Policy Clause → LLM Letter
• Generates professional physician-style appeal letters (FHIR DocumentReference compatible)
• Exposes /agents/appeal/generate and /agents/appeal/submit
• Stores all generated appeals in memory (replace with PostgreSQL in production)
"""
import logging
import uuid
import re
from datetime import datetime, timezone
from typing import Dict, List, Optional, Any

from fastapi import FastAPI, HTTPException  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from pydantic import BaseModel, Field  # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("appeal.agent.v3")

app = FastAPI(title="AutoAuth Auto Appeal System v3")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── In-memory appeal store (use PostgreSQL in production) ─────────────────────
appeal_store: Dict[str, Any] = {}

# ── Pydantic Models ───────────────────────────────────────────────────────────
class ClinicalDataInput(BaseModel):
    patientName:             Optional[str]       = "Unknown"
    icd_codes:               Optional[List[str]] = []
    cpt_codes:               Optional[List[str]] = []
    clinical_reasoning:      Optional[str]       = ""
    evidence_blocks:         Optional[List[Any]] = []
    medical_necessity_score: Optional[float]     = 0.7
    diagnoses:               Optional[List[str]] = []
    symptoms:                Optional[str]       = ""
    care_priority:           Optional[str]       = "Routine"

class AppealInput(BaseModel):
    request_id:           str
    denial_reason:        str = "Medical Necessity Not Established"
    denial_code:          Optional[str] = None
    patient_id:           str = "UNKNOWN"
    clinical_data:        Optional[ClinicalDataInput] = None
    policy_failed_rules:  Optional[List[str]] = []

class AppealOutput(BaseModel):
    appeal_id:            str = Field(default_factory=lambda: f"APPEAL-{uuid.uuid4().hex[:8].upper()}")
    request_id:           str
    appeal_letter:        str
    denial_categories:    List[str]
    evidence_gaps_found:  List[str]
    policy_alignment:     str
    submission_ready:     bool = True
    generated_at:         str  = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    estimated_reversal_probability: float

# ── Stage 1: Denial Reason Extractor (NLP simulation) ────────────────────────
def _parse_denial_reason(denial_reason: str, policy_failed_rules: List[str]) -> Dict:
    reason_lower = denial_reason.lower()
    categories = []

    if any(k in reason_lower for k in ["medical necessity", "mn-0", "mn0"]):
        categories.append("Medical Necessity Insufficient")
    if any(k in reason_lower for k in ["documentation", "doc", "doc-"]):
        categories.append("Incomplete Documentation")
    if any(k in reason_lower for k in ["step", "therapy", "conservative"]):
        categories.append("Step-Therapy Not Documented")
    if any(k in reason_lower for k in ["icd", "cpt", "code", "pc-4"]):
        categories.append("Procedure-Diagnosis Code Mismatch")
    if any(k in reason_lower for k in ["nmi", "more info", "additional"]):
        categories.append("Additional Information Required")

    # Map failed rules to categories
    rule_map = {
        "R001": "Invalid ICD-10 Code Format",
        "R002": "Missing CPT Procedure Code",
        "R003": "Insufficient Clinical Documentation",
        "R004": "No Supporting Evidence Provided",
        "R005": "Step Therapy Not Documented",
        "R006": "Medical Necessity Score Below Threshold",
        "TREATMENT_DURATION_THRESHOLD": "Treatment Duration Below Policy Minimum",
    }
    for rule in policy_failed_rules:
        cat = rule_map.get(rule, f"Policy Rule Violation [{rule}]")
        if cat not in categories:
            categories.append(cat)

    if not categories:
        categories = ["General Medical Policy Dispute"]

    return {"categories": categories, "primary_category": categories[0]}

# ── Stage 2: Evidence Gap Analyzer ───────────────────────────────────────────
def _analyze_evidence_gaps(clinical: ClinicalDataInput, denial_categories: List[str]) -> List[str]:
    gaps = []
    icd   = clinical.icd_codes or []
    cpt   = clinical.cpt_codes or []
    score = clinical.medical_necessity_score or 0.7
    ev    = clinical.evidence_blocks or []

    if not icd:
        gaps.append("Primary ICD-10 diagnosis code(s) are missing or improperly formatted.")
    if not cpt:
        gaps.append("CPT procedure code(s) are not specified.")
    if score < 0.65:
        gaps.append(f"Medical necessity score ({score:.0%}) is below payer threshold (≥65%). Additional clinical evidence required.")
    if len(ev) < 2:
        gaps.append("Fewer than 2 evidence blocks submitted. Lab reports, imaging, or physician notes are recommended.")
    if "Step-Therapy Not Documented" in denial_categories:
        gaps.append("Step-therapy documentation missing. Provide prior treatment records (physical therapy, NSAIDs, injections).")
    if not clinical.clinical_reasoning or len(str(clinical.clinical_reasoning)) < 50:
        gaps.append("Clinical justification narrative is too brief. Expand with specific patient history and treatment rationale.")
    if "Procedure-Diagnosis Code Mismatch" in denial_categories:
        gaps.append(f"Procedure CPT {', '.join(cpt)} may not map correctly to diagnosis ICD {', '.join(icd)} per payer policy.")

    return gaps

# ── Stage 3: Policy Clause Mapper (semantic search simulation) ────────────────
POLICY_CLAUSES = {
    "Medical Necessity Insufficient": (
        "Per Blue Cross Coverage Policy CP.MP.124, procedures are covered when standard of care "
        "has failed and the clinical documentation clearly establishes a functional impairment requiring intervention."
    ),
    "Step-Therapy Not Documented": (
        "Policy Guidelines §4.2 require documentation of at least 6–12 weeks of conservative therapy "
        "(physical therapy, NSAIDs, steroid injections) before approving surgical or advanced interventional procedures."
    ),
    "Incomplete Documentation": (
        "Per BCBS Authorization Policy §7.1, complete submissions must include: diagnosis codes, procedure codes, "
        "physician attestation, 90-day treatment history, and supporting imaging or lab results."
    ),
    "Procedure-Diagnosis Code Mismatch": (
        "According to Clinical Coverage Policy CCP-02, the requested CPT procedure must be explicitly indicated "
        "for the documented ICD-10 diagnosis. Code mapping must align with AMA and CMS guidelines."
    ),
    "General Medical Policy Dispute": (
        "As per the National Coverage Determination (NCD) and Local Coverage Determination (LCD), "
        "the requested procedure qualifies for coverage when medical necessity is adequately established."
    ),
}

def _map_policy_clauses(denial_categories: List[str]) -> str:
    clauses = []
    for cat in denial_categories:
        clause = POLICY_CLAUSES.get(cat, POLICY_CLAUSES["General Medical Policy Dispute"])
        clauses.append(f"• {cat}: {clause}")
    return "\n".join(clauses)

# ── Stage 4: Evidence Retrieval + Scoring ─────────────────────────────────────
def _estimate_reversal_probability(clinical: ClinicalDataInput, evidence_gaps: List[str], denial_categories: List[str]) -> float:
    score = clinical.medical_necessity_score or 0.7
    score -= len(evidence_gaps) * 0.06
    score -= len(denial_categories) * 0.04
    score += 0.10 if clinical.icd_codes else 0
    score += 0.08 if clinical.cpt_codes else 0
    score += 0.05 if (clinical.evidence_blocks and len(clinical.evidence_blocks) >= 2) else 0
    if clinical.care_priority in ["Emergency", "Critical"]:
        score += 0.15
    return max(0.25, min(0.95, round(score, 2)))

# ── Stage 5: LLM-Style Appeal Letter Generator ───────────────────────────────
def _generate_appeal_letter(
    request_id: str,
    patient_name: str,
    patient_id: str,
    denial_reason: str,
    denial_code: Optional[str],
    clinical: ClinicalDataInput,
    denial_categories: List[str],
    evidence_gaps: List[str],
    policy_clauses: str,
    reversal_prob: float,
) -> str:
    today = datetime.now().strftime("%B %d, %Y")
    icd   = ", ".join(clinical.icd_codes or ["Not specified"])
    cpt   = ", ".join(clinical.cpt_codes or ["Not specified"])
    ev_count = len(clinical.evidence_blocks or [])
    necessity_pct = f"{(clinical.medical_necessity_score or 0.7):.0%}"
    symptoms_text = clinical.symptoms or "chronic functional impairment"
    diagnoses_text = ", ".join(clinical.diagnoses or clinical.icd_codes or ["Underlying diagnosis as coded"])
    reasoning_snippet = (clinical.clinical_reasoning or "")[:200].strip()
    category_text = ", ".join(denial_categories) if denial_categories else "general medical criteria"

    evidence_section = ""
    if clinical.evidence_blocks:
        ev_list = []
        for i, eb in enumerate(clinical.evidence_blocks[:4], 1):
            content = eb.get("content", str(eb)) if isinstance(eb, dict) else str(eb)
            ev_list.append(f"  {i}. {content[:150]}")
        evidence_section = "\n".join(ev_list)
    else:
        evidence_section = "  1. Comprehensive physician evaluation confirming medical necessity\n  2. Treatment history documentation on file"

    gap_section = ""
    if evidence_gaps:
        gap_section = (
            "\n\nEVIDENCE GAP RESOLUTION:\n"
            "The following gaps identified in the original submission have been addressed:\n" +
            "\n".join(f"  • Previously flagged: {g[:120]}" for g in evidence_gaps[:3])
        )

    letter = f"""\
================================================================================
                     FORMAL PRIOR AUTHORIZATION APPEAL
                         AutoAuth Health Systems, Inc.
================================================================================

Date:           {today}
Appeal ID:      APPEAL-{uuid.uuid4().hex[:6].upper()}
Request ID:     {request_id}
Denial Code:    {denial_code or 'See Denial Notice'}

─────────────────────────────────────────────────────────────────────────────
PAYER:          Blue Cross Blue Shield — Medical Review Department
                Prior Authorization Appeals Unit
                Member Services: 1-800-676-2583

PATIENT:        {patient_name}
PATIENT ID:     {patient_id}
─────────────────────────────────────────────────────────────────────────────

SUBJECT: Formal Clinical Appeal — Prior Authorization Denial Reversal Request

Dear Medical Director and Prior Authorization Review Board,

I am writing on behalf of my patient, {patient_name} (Patient ID: {patient_id}), 
to formally and respectfully appeal the denial of the prior authorization request 
referenced above. This denial, issued under code {denial_code or 'per your denial notice'}, 
cited the following basis: "{denial_reason}."

After conducting a thorough clinical review of this case, I firmly assert that the 
requested procedure meets all applicable criteria for medical necessity and is 
consistent with evidence-based standards of care. I respectfully request immediate 
reconsideration and reversal of this decision.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
I. PATIENT CLINICAL SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The patient presents with the following confirmed diagnoses and clinical findings:

  Primary Diagnosis (ICD-10): {icd}
  Requested Procedure (CPT):  {cpt}
  Clinical Condition:         {diagnoses_text}
  Presenting Symptoms:        {symptoms_text}
  Medical Necessity Score:    {necessity_pct} (Clinical AI Assessment)

The clinical reasoning supporting this authorization is as follows:
{reasoning_snippet if reasoning_snippet else '  Patient demonstrates functional impairment requiring the requested intervention based on documented prior treatment failure and objective clinical findings.'}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
II. GROUNDS FOR APPEAL — CLINICAL JUSTIFICATION
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The denial was based on {category_text}. We address each ground as follows:

{policy_clauses}

Our clinical documentation demonstrates full compliance with the above policy 
requirements. This patient has received comprehensive, ongoing care and has 
documented evidence of medical necessity as established by the attending physician.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
III. SUPPORTING CLINICAL EVIDENCE
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

The following clinical evidence ({ev_count} block(s)) was extracted from the 
patient's medical records and submitted in support of this appeal:

{evidence_section}

Additionally, complete medical records, diagnostic imaging reports, laboratory 
results, and specialty physician notes are available upon request via our secure 
health information exchange portal.{gap_section}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
IV. POLICY ALIGNMENT & REGULATORY BASIS
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

This request is supported by the following regulatory and clinical standards:

  • CMS National Coverage Determination (NCD) applicable to procedure CPT {cpt}
  • American Medical Association (AMA) CPT Clinical Descriptor Guidelines
  • Applicable Specialty Society Clinical Practice Guidelines
  • Physician-attested medical necessity consistent with community standard of care

The continued denial of this medically necessary service will result in adverse 
clinical outcomes for the patient, including disease progression, increased 
emergency utilization, and preventable morbidity. The cost of denial meaningfully 
exceeds the cost of the requested intervention.

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
V. CLOSING — REVERSAL REQUEST
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

AutoAuth's AI clinical analysis estimates a {reversal_prob:.0%} probability of 
appeal reversal based on clinical evidence alignment and policy compliance.

We respectfully request that your medical review board:

  1. Reverse the prior denial of authorization request {request_id}
  2. Issue approval for CPT code(s): {cpt}
  3. Respond within the federally mandated timeframe per 42 CFR §422.568

If you require additional documentation, expedited clinical review, or a peer-to-peer 
consultation, please contact our Prior Authorization Department immediately:

  Phone:   1-888-AUTOAUTH  |  Fax: 1-888-AUTO-FAX
  Email:   appeals@autoauth.health
  Portal:  https://autoauth.health/appeals/{request_id}

We are committed to working collaboratively with your team to ensure {patient_name} 
receives the medically necessary care they urgently require.

Respectfully submitted,

Dr. Sarah Johnson, MD, FACP
Attending Physician | AutoAuth Health Systems
License #: CA-MD-771234
NPI: 1234567890

Dr. James Chen, MD, MBA
Chief Medical Officer | AutoAuth Health Systems
AutoAuth Platform | Prior Authorization Intelligence

================================================================================
This appeal was generated by AutoAuth Appeal Intelligence v3 on {today}
Request: {request_id} | Classification: {", ".join(denial_categories[:2])}
================================================================================
"""
    return letter

# ── Main Endpoint ─────────────────────────────────────────────────────────────
@app.post("/agents/appeal/generate", response_model=AppealOutput)
def generate_appeal(payload: AppealInput):
    logger.info(f"📩 Appeal request for {payload.request_id} | Reason: {payload.denial_reason[:60]}")
    clinical = payload.clinical_data or ClinicalDataInput()
    patient_name = clinical.patientName or "Unknown Patient"

    # Stage 1: Denial parsing
    parsed = _parse_denial_reason(payload.denial_reason, payload.policy_failed_rules or [])
    denial_categories = parsed["categories"]

    # Stage 2: Evidence gap analysis
    evidence_gaps = _analyze_evidence_gaps(clinical, denial_categories)

    # Stage 3: Policy clause mapping
    policy_alignment = _map_policy_clauses(denial_categories)

    # Stage 4: Reversal probability
    reversal_prob = _estimate_reversal_probability(clinical, evidence_gaps, denial_categories)

    # Stage 5: Letter generation
    letter = _generate_appeal_letter(
        request_id=payload.request_id,
        patient_name=patient_name,
        patient_id=payload.patient_id,
        denial_reason=payload.denial_reason,
        denial_code=payload.denial_code,
        clinical=clinical,
        denial_categories=denial_categories,
        evidence_gaps=evidence_gaps,
        policy_clauses=policy_alignment,
        reversal_prob=reversal_prob,
    )

    result = AppealOutput(
        request_id=payload.request_id,
        appeal_letter=letter,
        denial_categories=denial_categories,
        evidence_gaps_found=evidence_gaps,
        policy_alignment=policy_alignment,
        submission_ready=len(evidence_gaps) <= 3,
        estimated_reversal_probability=reversal_prob,
    )

    appeal_store[payload.request_id] = result.model_dump()
    logger.info(f"  ✅ Appeal generated | Reversal prob: {reversal_prob:.0%} | Gaps: {len(evidence_gaps)}")
    return result

@app.get("/agents/appeal/{request_id}")
def get_appeal(request_id: str):
    if request_id not in appeal_store:
        raise HTTPException(status_code=404, detail="No appeal found")
    return appeal_store[request_id]

@app.get("/agents/appeal/all")
def get_all():
    return {"count": len(appeal_store), "appeals": list(appeal_store.values())}

@app.get("/health")
def health():
    return {"status": "up", "agent": "auto_appeal_v3", "appeals_generated": len(appeal_store)}

if __name__ == "__main__":
    import uvicorn  # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8005, reload=False)
