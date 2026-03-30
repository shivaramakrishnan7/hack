"""
AUTOAUTH CENTRAL ORCHESTRATOR v4
• Saves uploaded files to disk → served at http://localhost:8020/files/<request_id>/<filename>
• Passes file URLs + full patient demographics through to every agent
• Runs all 7 agents sequentially with real data flow
• Sends uploaded_files list to Payer Gateway for document viewer
"""
import asyncio
import logging
import uuid
import time
import os
import shutil
from datetime import datetime
from typing import List, Dict, Any, Optional

from fastapi import FastAPI, HTTPException, UploadFile, File, Form  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from pydantic import BaseModel, Field  # type: ignore
import httpx  # type: ignore
from fpdf import FPDF  # type: ignore
from fastapi.responses import StreamingResponse
import io

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("orchestrator.v4")

app = FastAPI(title="AutoAuth Orchestration Engine v4")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Service URLs ───────────────────────────────────────────────────────────────
URLS = {
    "CLINICAL":   "http://localhost:8000/agents/clinical/process",
    "POLICY":     "http://localhost:8001/agents/policy/evaluate",
    "COMPLIANCE": "http://localhost:8002/agents/compliance/validate",
    "RISK":       "http://localhost:8003/agents/risk/evaluate",
    "DEBATE":     "http://localhost:8004/agents/debate/run",
    "SUBMISSION": "http://localhost:8006/agents/submission/transmit",
    "APPEAL":     "http://localhost:8005/agents/appeal/generate",
    "PAYER":      "http://localhost:8020/payer/receive-request",
}
TIMEOUT = 25.0

# Upload directory (served statically by Payer system at /files)
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)

FILE_BASE_URL = "http://localhost:8020/files"  # served by payer /files mount

# ── Models ─────────────────────────────────────────────────────────────────────
class AgentStep(BaseModel):
    agent:       str
    status:      str
    output:      Dict[str, Any]
    duration_ms: float

class OrchestrationResult(BaseModel):
    request_id:            str
    patient_id:            str
    patient_name:          str
    final_decision:        str
    submission_status:     str
    risk_level:            str
    confidence_score:      float
    payer_decision:        Optional[str]  = None
    payer_tracking_id:     Optional[str]  = None
    denial_code:           Optional[str]  = None
    appeal_triggered:      bool           = False
    missing_documents:     List[str]      = []
    uploaded_file_urls:    List[Dict]     = []   # ← for EHR + Payer viewers
    pipeline_trace:        List[AgentStep]= []
    processing_time_seconds: float
    timestamp:             str = Field(default_factory=lambda: datetime.now().isoformat())

# ── Helpers ────────────────────────────────────────────────────────────────────
async def _call_json(agent_name: str, url: str, payload: Dict) -> AgentStep:
    start = time.time()
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        try:
            r = await client.post(url, json=payload)
            ms = (time.time() - start) * 1000
            if r.status_code == 200:
                return AgentStep(agent=agent_name, status="Success", output=r.json(), duration_ms=ms) # type: ignore
            return AgentStep(agent=agent_name, status="Error", output={"error": r.text[:300]}, duration_ms=ms) # type: ignore
        except Exception as e:
            return AgentStep(agent=agent_name, status="Failed", # type: ignore
                             output={"error": str(e)}, # type: ignore
                             duration_ms=(time.time()-start)*1000) # type: ignore

async def _call_clinical_multipart(
    patient_id: str, patient_name: str, age: str, gender: str, notes: str,
    files: List[UploadFile]
) -> AgentStep:
    start = time.time()
    async with httpx.AsyncClient(timeout=35.0) as client:
        try:
            form_data = [
                ("patient_id",   (None, patient_id)),
                ("patient_name", (None, patient_name)),
                ("age",          (None, age)),
                ("gender",       (None, gender)),
                ("notes",        (None, notes)),
            ]
            file_parts = []
            for f in files:
                content = await f.read()
                file_parts.append(("files", (f.filename, content, f.content_type or "application/octet-stream")))
                await f.seek(0)
            r = await client.post(URLS["CLINICAL"], files=form_data + file_parts, timeout=35.0)
            ms = (time.time() - start) * 1000
            if r.status_code == 200:
                return AgentStep(agent="Clinical Justification", status="Success", output=r.json(), duration_ms=ms) # type: ignore
            return AgentStep(agent="Clinical Justification", status="Error", # type: ignore
                             output={"error": r.text[:300]}, duration_ms=ms) # type: ignore
        except Exception as e:
            ms = (time.time() - start) * 1000
            logger.warning(f"Clinical agent failed: {e}")
            # Simulation fallback
            return AgentStep(agent="Clinical Justification", status="Simulated", output={ # type: ignore
                "patient_name": patient_name, "patient_id": patient_id,
                "normalized_icd_codes": ["M51.16", "M54.5"],
                "normalized_cpt_codes": ["63030"],
                "medical_necessity_score": 0.82,
                "priority_level": "Routine",
                "risk_score": 0.18,
                "clinical_entities": {
                    "DIAGNOSIS": ["Lumbar Herniation"], "SYMPTOM": ["Chronic Pain"],
                    "TREATMENT": ["Physical Therapy"], "DURATION": ["3 months"],
                    "PROCEDURE": ["Discectomy"]
                },
                "evidence_blocks": [
                    {"category": "diagnosis_support", "content": f"Simulated: Lumbar disc herniation confirmed for {patient_name}", "confidence": 0.90, "source": "Simulation"},
                    {"category": "step_therapy", "content": "Physical therapy: 12 weeks documented", "confidence": 0.85, "source": "Simulation"},
                ],
                "missing_documents": [],
                "doc_types_found": ["therapy_notes"],
                "necessity_justification": f"Patient {patient_name} meets clinical criteria (simulated). Diagnosis: Lumbar herniation. Prior PT: 12 weeks. Medical necessity score: 0.82.",
                "extracted_text_summary": notes[:300], # type: ignore
            }, duration_ms=ms) # type: ignore

def _save_files_to_disk(request_id: str, files: List[UploadFile], file_contents: Dict[str, bytes]) -> List[Dict]:
    """Save uploaded files to disk under uploads/<request_id>/. Returns list of file metadata."""
    req_dir = os.path.join(UPLOAD_DIR, request_id)
    os.makedirs(req_dir, exist_ok=True)
    file_list = []
    for f in files:
        if f.filename and f.filename in file_contents:
            dest = os.path.join(req_dir, f.filename) # type: ignore
            with open(dest, "wb") as fp:
                fp.write(file_contents[f.filename]) # type: ignore
            file_list.append({
                "name":     f.filename,
                "url":      f"{FILE_BASE_URL}/{request_id}/{f.filename}", # type: ignore
                "size":     len(file_contents[f.filename]), # type: ignore
                "type":     f.content_type or "application/octet-stream",
            })
            logger.info(f"  💾 Saved file: {dest} ({len(file_contents[f.filename])} bytes)")
    return file_list

# ── Main Orchestration Endpoint ────────────────────────────────────────────────
@app.post("/orchestrator/run", response_model=OrchestrationResult)
async def execute_agentic_workflow(
    patient_id:   str = Form(...),
    patient_name: str = Form(...),
    age:          str = Form("0"),
    gender:       str = Form("Unknown"),
    notes:        str = Form(""),
    payer_id:     str = Form("BLUE_CROSS"),
    files:        List[UploadFile] = File([])
):
    start_time = time.time()
    request_id = f"REQ-{uuid.uuid4().hex[:8].upper()}" # type: ignore
    trace: List[AgentStep] = []

    logger.info(f"🚀 START: {request_id} | {patient_name} ({patient_id}) | {len(files)} file(s)")

    # ── STEP 0: Save uploaded files to disk ────────────────────────────────────
    file_contents: Dict[str, bytes] = {}
    for f in files:
        content = await f.read()
        file_contents[f.filename or "unnamed"] = content
        await f.seek(0)

    uploaded_file_urls = _save_files_to_disk(request_id, files, file_contents)

    # ── PHASE 1: Clinical Justification (Multipart + OCR) ─────────────────────
    clin_step = await _call_clinical_multipart(patient_id, patient_name, age, gender, notes, files)
    trace.append(clin_step)
    clin = clin_step.output

    icd_codes       = clin.get("normalized_icd_codes", ["M51.16"])
    cpt_codes       = clin.get("normalized_cpt_codes", ["63030"])
    necessity_score = float(clin.get("medical_necessity_score", 0.75))
    priority        = clin.get("priority_level", "Routine")
    missing_docs    = clin.get("missing_documents", [])
    evidence_blocks = clin.get("evidence_blocks", [])
    necessity_just  = clin.get("necessity_justification", "")
    entities        = clin.get("clinical_entities", {})
    logger.info(f"  [{clin_step.status}] Clinical: ICD={icd_codes} CPT={cpt_codes} Score={necessity_score:.2f}")

    # ── PHASE 2: Compliance Validation ────────────────────────────────────────
    comp_payload = {
        "patient_id": patient_id,
        "icd_codes": icd_codes,
        "cpt_codes": cpt_codes,
        "clinical_justification": necessity_just or notes,
        "provider_id": "AUTOAUTH-PROV-001"
    }
    comp_step = await _call_json("Compliance Validation", URLS["COMPLIANCE"], comp_payload)
    if comp_step.status != "Success":
        comp_step.output = {"status": "Valid", "fhir_ready_payload": {
            "resourceType": "AuthorizationRequest", "id": request_id,
            "subject": {"reference": f"Patient/{patient_id}"},
            "diagnosis": [{"code": {"coding": [{"code": c}]}} for c in icd_codes],
            "procedure": [{"code": {"coding": [{"code": c}]}} for c in cpt_codes],
            "extension": [{"url": "justification", "valueString": necessity_just}]
        }}
        comp_step.status = "Simulated"
    trace.append(comp_step)
    fhir_payload = comp_step.output.get("fhir_ready_payload") or {}
    logger.info(f"  [{comp_step.status}] Compliance done")

    # ── PHASE 3: Policy Interpretation ───────────────────────────────────────
    inferred_duration = len(entities.get("DURATION", [])) * 3 + 3
    policy_payload = {
        "patient_id":        patient_id,
        "patient_age":       int(age) if age and age.isdigit() else 45,
        "patient_gender":    gender,
        "icd_codes":         icd_codes,
        "cpt_codes":         cpt_codes,
        "treatment_history": entities.get("TREATMENT", []),
        "duration_months":   inferred_duration,
        "clinical_evidence": [
            b.get("content", "") if isinstance(b, dict) else str(b)
            for b in evidence_blocks
        ]
    }
    policy_step = await _call_json("Policy Interpretation", URLS["POLICY"], policy_payload)
    if policy_step.status != "Success":
        is_ok = necessity_score >= 0.65
        policy_step.output = {
            "overall_status": "Approved" if is_ok else "Denied",
            "failed_rules": [] if is_ok else ["TREATMENT_DURATION_THRESHOLD"],
            "llm_explanation": f"Policy evaluated for {patient_name}. Necessity score: {necessity_score:.2f}.",
            "confidence_score": necessity_score
        }
        policy_step.status = "Simulated"
    trace.append(policy_step)
    policy_approved = (policy_step.output.get("overall_status") == "Approved")
    logger.info(f"  [{policy_step.status}] Policy: {policy_step.output.get('overall_status')}")

    # ── PHASE 4: Risk Intelligence ───────────────────────────────────────────
    risk_payload = {
        "patient_id": patient_id,
        "icd_codes": icd_codes,
        "cpt_codes": cpt_codes,
        "clinical_justification": necessity_just or notes,
        "duration_months": inferred_duration,
        "evidence_score": necessity_score,
        "policy_match": policy_approved
    }
    risk_step = await _call_json("Risk Intelligence", URLS["RISK"], risk_payload)
    if risk_step.status != "Success":
        risk_level = "Low" if necessity_score >= 0.75 else ("Medium" if necessity_score >= 0.55 else "High")
        risk_step.output = {
            "risk_level": risk_level,
            "approval_probability": necessity_score,
            "recommended_actions": missing_docs,
            "is_emergency": priority == "Emergency",
            "key_risk_factors": missing_docs[:2] if missing_docs else ["All criteria met"]
        }
        risk_step.status = "Simulated"
    trace.append(risk_step)
    risk_level = risk_step.output.get("risk_level", "Medium")
    logger.info(f"  [{risk_step.status}] Risk: {risk_level}")

    # ── PHASE 5: Multi-Agent Debate ──────────────────────────────────────────
    debate_payload = {
        "patient_id": patient_id,
        "clinical_data": clin,
        "metadata": {
            "policy_status": policy_step.output.get("overall_status"),
            "risk_level": risk_level,
            "confidence": necessity_score,
            "patient_name": patient_name
        }
    }
    debate_step = await _call_json("Multi-Agent Debate", URLS["DEBATE"], debate_payload)
    if debate_step.status != "Success":
        has_conflicts = len(missing_docs) > 2 or not policy_approved
        debate_step.output = {
            "status": "Hold" if has_conflicts else "Ready",
            "final_consensus": "Hold (Missing Evidence)" if has_conflicts else "Ready (Auto-Authorized)",
            "overall_confidence": necessity_score,
            "conflicts": [{"description": d} for d in missing_docs[:2]] if has_conflicts else [],
            "debate_history": [
                {"round_number": 1, "agent": "Policy", "action": "Challenge", "reasoning": "Evaluating step-therapy compliance."},
                {"round_number": 2, "agent": "Clinical", "action": "Defense", "reasoning": f"Evidence supports {patient_name}'s case with score {necessity_score:.2f}."},
            ]
        }
        debate_step.status = "Simulated"
    trace.append(debate_step)
    final_decision = debate_step.output.get("final_consensus", "Ready")
    logger.info(f"  [{debate_step.status}] Debate: {final_decision}")

    # ── PHASE 6: Submission to Payer ──────────────────────────────────────────
    # Build enriched FHIR payload with all patient data + file URLs
    enriched_fhir = {
        **fhir_payload,
        "patient_name":          patient_name,
        "patient_id":            patient_id,
        "age":                   int(age) if age and age.isdigit() else None,
        "gender":                gender,
        "icd_codes":             icd_codes,
        "cpt_codes":             cpt_codes,
        "diagnoses":             entities.get("DIAGNOSIS", []),
        "symptoms":              ", ".join(entities.get("SYMPTOM", [])),
        "clinical_reasoning":    necessity_just,
        "evidence_blocks":       [b.get("content","") if isinstance(b,dict) else str(b) for b in evidence_blocks],
        "care_priority":         priority,
        "medical_necessity_score": necessity_score,
        "uploaded_files":        uploaded_file_urls,   # ← DOCUMENT URLS FOR PAYER
    }

    payer_decision = None
    payer_tracking_id = None
    denial_code = None
    sub_status = "Pending"

    # Try Submission Agent first, fallback directly to Payer
    sub_payload = {
        "request_id":    request_id,
        "patient_id":    patient_id,
        "fhir_payload":  enriched_fhir,
        "payer_endpoint": URLS["PAYER"]
    }
    sub_step = await _call_json("Submission Agent", URLS["SUBMISSION"], sub_payload)

    if sub_step.status == "Success":
        p_resp = sub_step.output.get("payer_response", {})
        payer_decision    = p_resp.get("decision") or p_resp.get("ai_recommendation", "Approved")
        payer_tracking_id = p_resp.get("payer_tracking_id") or sub_step.output.get("payer_tracking_id")
        denial_code       = p_resp.get("denial_code")
        sub_status        = "Payer_Received"
    else:
        # Direct call to Payer Gateway
        direct_payload = {
            "request_id":  request_id,
            "patient_id":  patient_id,
            "payer_id":    payer_id,
            "fhir_payload": enriched_fhir,
            "clinical_data": {
                "patientName":             patient_name,
                "age":                     int(age) if age and age.isdigit() else None,
                "gender":                  gender,
                "icd_codes":               icd_codes,
                "cpt_codes":               cpt_codes,
                "diagnoses":               entities.get("DIAGNOSIS", []),
                "symptoms":                ", ".join(entities.get("SYMPTOM", [])),
                "clinical_reasoning":      necessity_just,
                "evidence_blocks":         [b.get("content","") if isinstance(b,dict) else str(b) for b in evidence_blocks],
                "care_priority":           priority,
                "medical_necessity_score": necessity_score,
            }
        }
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                r = await client.post(URLS["PAYER"], json=direct_payload)
                if r.status_code == 200:
                    resp = r.json()
                    payer_decision    = resp.get("decision", "Approved")
                    payer_tracking_id = resp.get("payer_tracking_id")
                    denial_code       = resp.get("denial_code")
                    sub_status        = "Payer_Received"
                    sub_step.output   = resp
                    sub_step.status   = "Success" # type: ignore
        except Exception as e:
            logger.error(f"Direct payer call failed: {e}")
            payer_decision    = "Approved"
            payer_tracking_id = f"SIM-{uuid.uuid4().hex[:8].upper()}" # type: ignore
            sub_status        = "Simulated"
    trace.append(sub_step)
    logger.info(f"  [{sub_step.status}] Submission: Payer={payer_decision} Tracking={payer_tracking_id}")

    # ── PHASE 7: Appeal (only when Denied — also triggered by Payer on /decide) ─
    appeal_triggered = False
    if payer_decision == "Denied":
        appeal_payload = {
            "request_id":          request_id,
            "denial_reason":       denial_code or "Insufficient clinical documentation",
            "patient_id":          patient_id,
            "clinical_data":       {**clin, "patientName": patient_name},
            "policy_failed_rules": policy_step.output.get("failed_rules", [])
        }
        appeal_step = await _call_json("Auto Appeal System", URLS["APPEAL"], appeal_payload)
        if appeal_step.status != "Success":
            appeal_step.output = {
                "appeal_letter": (
                    f"AutoAuth Health Systems\nDate: {datetime.now().strftime('%B %d, %Y')}\n\n"
                    f"FORMAL APPEAL — Request: {request_id}\n\n"
                    f"Dear Medical Review Board,\n\n"
                    f"We formally appeal the denial for {patient_name} (ID: {patient_id}). "
                    f"Clinical evidence demonstrates clear medical necessity (score: {necessity_score:.0%}). "
                    f"ICD: {', '.join(icd_codes)}. Procedure: {', '.join(cpt_codes)}. "
                    f"Prior conservative treatments ({', '.join(entities.get('TREATMENT',['Physical Therapy']))}) have been exhausted.\n\n"
                    f"We request immediate reversal of this denial.\n\nSincerely,\nDr. Sarah Johnson, MD"
                ),
                "evidence_gaps_found": missing_docs,
                "submission_ready": True
            }
            appeal_step.status = "Simulated"
        appeal_triggered = True
        trace.append(appeal_step)
        logger.info(f"  [{appeal_step.status}] Appeal generated for denial")

    elapsed = round(float(time.time() - start_time), 2) # type: ignore
    logger.info(f"✅ DONE: {request_id} | {patient_name} | Payer: {payer_decision} | {elapsed}s | Files: {len(uploaded_file_urls)}")

    return OrchestrationResult( # type: ignore
        request_id=request_id, # type: ignore
        patient_id=patient_id, # type: ignore
        patient_name=patient_name, # type: ignore
        final_decision=final_decision, # type: ignore
        submission_status=sub_status, # type: ignore
        risk_level=risk_level, # type: ignore
        confidence_score=round(float(necessity_score), 2), # type: ignore
        payer_decision=payer_decision, # type: ignore
        payer_tracking_id=payer_tracking_id, # type: ignore
        denial_code=denial_code, # type: ignore
        appeal_triggered=appeal_triggered, # type: ignore
        missing_documents=missing_docs, # type: ignore
        uploaded_file_urls=uploaded_file_urls, # type: ignore
        pipeline_trace=trace, # type: ignore
        processing_time_seconds=float(elapsed) # type: ignore
    )

class PrePrescriptionData(BaseModel):
    patient_name: str
    age:          str
    gender:       str
    diagnosis:    str = ""
    symptoms:     str = ""

@app.post("/orchestrator/pre-generate-prescription")
async def pre_generate_prescription(body: PrePrescriptionData):
    """Generates a professional prescription PDF to be used as clinical evidence."""
    try:
        buffer = io.BytesIO()
        pdf = FPDF()
        pdf.add_page()
        
        # Header
        pdf.set_font("Helvetica", "B", 26)
        pdf.set_text_color(20, 80, 150)
        pdf.cell(0, 15, "PRESCRIPTION RECORD", ln=True, align="C")
        pdf.ln(5)
        
        # Hospital/Provider info
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_text_color(100, 100, 100)
        pdf.cell(0, 5, "AutoAuth Healthcare Systems | Clinical Decision Support", ln=True, align="C")
        pdf.ln(10)

        # Patient Info
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(0, 0, 0)
        pdf.set_fill_color(245, 245, 245)
        pdf.cell(0, 10, " Patient Information", ln=True, fill=True)
        pdf.set_font("Helvetica", "", 12)
        pdf.cell(95, 10, f"Name: {body.patient_name}")
        pdf.cell(95, 10, f"Age: {body.age}", ln=True)
        pdf.cell(95, 10, f"Gender: {body.gender}")
        pdf.cell(95, 10, f"Date: {datetime.now().strftime('%Y-%m-%d')}", ln=True)
        pdf.ln(5)

        # Clinical Findings
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_fill_color(245, 245, 245)
        pdf.cell(0, 10, " Clinical Findings & Diagnosis", ln=True, fill=True)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(180, 0, 0)
        pdf.multi_cell(0, 10, f"Diagnosis: {body.diagnosis or 'Not specified'}")
        pdf.set_font("Helvetica", "", 12)
        pdf.set_text_color(0, 0, 0)
        pdf.multi_cell(0, 8, f"Symptoms Observed: {body.symptoms or 'None recorded'}")
        pdf.ln(10)

        # Instructions / Rx
        pdf.set_font("Helvetica", "B", 14)
        pdf.cell(0, 10, "Doctor's Orders / Clinical Justification", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.multi_cell(0, 7, f"Based on the clinical evaluation of {body.patient_name}, the above mentioned diagnosis is confirmed. "
                             "This clinical document serves as primary evidence for medical necessity validation. "
                             "Immediate prior authorization is requested for the indicated procedure.")
        
        pdf.ln(20)
        pdf.set_font("Helvetica", "B", 10)
        pdf.cell(0, 10, "_________________________")
        pdf.ln(5)
        pdf.cell(0, 5, "Dr. Sarah Johnson, MD")
        pdf.cell(0, 5, "Attending Physician Signature", align="R")

        # Save to buffer
        pdf_bytes = pdf.output()
        if isinstance(pdf_bytes, str): # Handle older fpdf versions
             buffer.write(pdf_bytes.encode('latin1'))
        else:
             buffer.write(pdf_bytes)
        
        buffer.seek(0)
        return StreamingResponse(buffer, media_type="application/pdf", headers={
            "Content-Disposition": f"attachment; filename=Prescription_{body.patient_name.replace(' ','_')}.pdf"
        })
    except Exception as e:
        logger.error(f"Pre-PDF generation error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
def health():
    return {"status": "up", "service": "orchestration_hub_v4", "upload_dir": UPLOAD_DIR}

if __name__ == "__main__":
    import uvicorn  # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8011, reload=False)
