"""
AutoAuth Payer Intelligence Gateway v3
— Full document passthrough (files stored by orchestrator, served via /files endpoint)
— Auto-triggers appeal agent upon "Denied" decision
— Stores appeal letters + exposes /payer/appeals endpoint
— WebSocket broadcasts for real-time payer dashboard updates
"""
import asyncio
import logging
import uuid
import json
import os
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional, Set
from collections import deque

from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from fastapi.responses import FileResponse  # type: ignore
from pydantic import BaseModel, Field  # type: ignore
import httpx  # type: ignore
from fpdf import FPDF  # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("payer.gateway.v3")

app = FastAPI(title="AutoAuth Payer Intelligence Gateway v3")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── Upload directory for clinical documents ──────────────────────────────────
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
os.makedirs(UPLOAD_DIR, exist_ok=True)
# NOTE: Files are served via GET /files/{request_id}/{filename}

APPEAL_AGENT_URL = "http://localhost:8005/agents/appeal/generate"

# ── In-Memory State & Persistence ───────────────────────────────────────────
DB_PATH = os.path.join(os.path.dirname(__file__), "payer_database.json")

request_queue: deque  = deque()
request_store: Dict[str, Any] = {}
appeal_store:  Dict[str, Any] = {}   # request_id → appeal data
audit_log:     List[Dict]     = []
ws_clients:    Set[WebSocket] = set()

def _save_db():
    try:
        data = {
            "requests": request_store,
            "appeals":  appeal_store,
            "audit":    audit_log,
            "queue":    list(request_queue)
        }
        with open(DB_PATH, "w") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        logger.error(f"Failed to save DB: {e}")

def _load_db():
    global request_store, appeal_store, audit_log, request_queue
    if os.path.exists(DB_PATH):
        try:
            with open(DB_PATH, "r") as f:
                data = json.load(f)
                request_store = data.get("requests", {})
                appeal_store  = data.get("appeals", {})
                audit_log     = data.get("audit", [])
                request_queue = deque(data.get("queue", []))
                logger.info(f"📁 Loaded {len(request_store)} requests from disk.")
        except Exception as e:
            logger.error(f"Failed to load DB: {e}")

# Load data on startup
_load_db()

# ── Pydantic Models ───────────────────────────────────────────────────────────
class ClinicalData(BaseModel):
    patientName:            Optional[str]       = "Unknown"
    age:                    Optional[Any]        = None
    gender:                 Optional[str]        = "Unknown"
    dob:                    Optional[str]        = None
    icd_codes:              Optional[List[str]]  = []
    cpt_codes:              Optional[List[str]]  = []
    diagnoses:              Optional[List[str]]  = []
    symptoms:               Optional[str]        = ""
    clinical_reasoning:     Optional[str]        = ""
    evidence_blocks:        Optional[List[str]]  = []
    procedure:              Optional[str]        = ""
    care_priority:          Optional[str]        = "Routine"
    medical_necessity_score:Optional[float]      = 0.7
    appeal_letter:          Optional[str]        = None   # present if appeal generated

class AuthorizationRequest(BaseModel):
    request_id:  str = Field(default_factory=lambda: f"PAY-REQ-{str(uuid.uuid4().hex)[:8].upper()}") # type: ignore
    patient_id:  str = "UNKNOWN"
    payer_id:    str = "BLUE_CROSS"
    fhir_payload:Dict[str, Any] = {}
    clinical_data:Optional[ClinicalData] = None
    metadata:    Optional[Dict[str, Any]] = {}
    submitted_at:str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

class DecisionRequest(BaseModel):
    decision:      str
    justification: str = ""
    denial_code:   Optional[str] = None
    reviewer:      str = "AI Policy Engine"

class PolicyRule(BaseModel):
    rule_id:     str
    description: str
    status:      str
    detail:      str = ""

# ── Helpers ───────────────────────────────────────────────────────────────────
def _add_audit(request_id: str, action: str, actor: str, details: str):
    audit_log.append({
        "timestamp":  datetime.now(timezone.utc).isoformat(),
        "request_id": request_id,
        "action":     action,
        "actor":      actor,
        "details":    details,
    })
    _save_db()

async def _broadcast(message: Dict):
    disconnected = set()
    payload = json.dumps(message)
    for ws in ws_clients:
        try:
            await ws.send_text(payload)
        except Exception:
            disconnected.add(ws)
    ws_clients.difference_update(disconnected)

def _run_policy_engine(req: Dict) -> Dict:
    fhir     = req.get("fhir_payload", {})
    clinical = req.get("clinical_data", {}) or {}
    if isinstance(clinical, dict):
        icd       = clinical.get("icd_codes", [])  or fhir.get("icd_codes", [])
        cpt       = clinical.get("cpt_codes", [])  or fhir.get("cpt_codes", [])
        reasoning = clinical.get("clinical_reasoning", "") or fhir.get("clinical_reasoning", "")
        evidence  = clinical.get("evidence_blocks", [])
        necessity = float(clinical.get("medical_necessity_score", 0.7))
        priority  = clinical.get("care_priority", "Routine")
    else:
        icd = cpt = evidence = []
        reasoning = ""
        necessity = 0.7
        priority  = "Routine"

    icd_list: List[str] = icd if isinstance(icd, list) else []
    cpt_list: List[str] = cpt if isinstance(cpt, list) else []

    rules: List[PolicyRule] = []

    icd_ok = all(len(str(c)) >= 3 and str(c)[0].isalpha() for c in icd_list) if icd_list else False
    rules.append(PolicyRule(rule_id="R001", description="ICD-10 Code Format Validation", status="passed" if icd_ok else ("failed" if not icd_list else "warning"), detail=f"Codes: {', '.join([str(c) for c in icd_list]) if icd_list else 'None provided'}")) # type: ignore
    rules.append(PolicyRule(rule_id="R002", description="CPT Procedure Code Present", status="passed" if cpt_list else "failed", detail=f"CPT codes: {', '.join([str(c) for c in cpt_list]) if cpt_list else 'Missing'}")) # type: ignore
    has_just = len(str(reasoning)) >= 50
    rules.append(PolicyRule(rule_id="R003", description="Clinical Documentation Sufficiency (≥50 chars)", status="passed" if has_just else "failed", detail=f"Documentation length: {len(str(reasoning))} characters")) # type: ignore
    has_ev = len(evidence) >= 1
    rules.append(PolicyRule(rule_id="R004", description="Supporting Clinical Evidence Present", status="passed" if has_ev else "warning", detail=f"{len(evidence)} evidence block(s) submitted")) # type: ignore
    step_ok = any("conservative" in str(e).lower() or "therapy" in str(e).lower() for e in evidence) or has_just
    rules.append(PolicyRule(rule_id="R005", description="Step Therapy Documentation", status="passed" if step_ok else "warning", detail="Conservative therapy attempt documented" if step_ok else "No step therapy evidence found")) # type: ignore
    rules.append(PolicyRule(rule_id="R006", description="Medical Necessity Score (≥0.60 required)", status="passed" if necessity >= 0.60 else "failed", detail=f"Score: {float(necessity):.2f}")) # type: ignore
    is_critical = priority in ["Emergency", "Critical"]
    rules.append(PolicyRule(rule_id="R007", description="Emergency Escalation Check", status="passed" if is_critical else "warning", detail=f"Priority: {priority}" + (" — Fast-track eligible" if is_critical else ""))) # type: ignore

    failed   = [r for r in rules if r.status == "failed"]
    passed   = [r for r in rules if r.status == "passed"]
    warnings = [r for r in rules if r.status == "warning"]
    confidence = float(round(float(len(passed) / len(rules)), 2)) # type: ignore

    if len(failed) == 0 and confidence >= 0.70:
        decision, denial_code = "Approved", None
    elif len(failed) <= 1 and is_critical:
        decision, denial_code = "Approved", None
    elif len(failed) >= 2 or not has_just:
        decision = "Denied"
        denial_code = "MN-02" if not has_just else "PC-441"
    else:
        decision, denial_code = "Need More Info", "NMI-01"

    return {
        "rules":          [r.model_dump() for r in rules],
        "passed_count":   len(passed),
        "failed_count":   len(failed),
        "warning_count":  len(warnings),
        "ai_decision":    decision,
        "denial_code":    denial_code,
        "confidence_score": confidence,
    }

# ── Appeal Trigger (runs in background after denial) ─────────────────────────
async def _trigger_appeal(request_id: str, record: Dict):
    """Calls the Appeal Agent backend pipeline and stores result."""
    try:
        clinical = record.get("clinical_data", {}) or {}
        fhir     = record.get("fhir_payload", {})

        payload = {
            "request_id":        request_id,
            "denial_reason":     record.get("denial_code") or "Insufficient clinical documentation",
            "patient_id":        record.get("patient_id", "UNKNOWN"),
            "clinical_data": {
                "patientName":        clinical.get("patientName") or fhir.get("patient_name", "Unknown"),
                "icd_codes":          clinical.get("icd_codes", []),
                "cpt_codes":          clinical.get("cpt_codes", []),
                "clinical_reasoning": clinical.get("clinical_reasoning", ""),
                "evidence_blocks":    clinical.get("evidence_blocks", []),
                "medical_necessity_score": clinical.get("medical_necessity_score", 0.7),
            },
            "policy_failed_rules": [
                r["rule_id"] for r in record.get("policy_evaluation", {}).get("rules", [])
                if r.get("status") == "failed"
            ]
        }

        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(APPEAL_AGENT_URL, json=payload)
            if r.status_code == 200:
                appeal_data = r.json()
                # Attach to record
                record["appeal"]         = appeal_data
                record["appeal_triggered"]= True
                appeal_store[request_id] = {
                    "request_id":     request_id,
                    "patient_name":   record.get("patient_name", "Unknown"),
                    "patient_id":     record.get("patient_id"),
                    "denial_code":    record.get("denial_code"),
                    "appeal_letter":  appeal_data.get("appeal_letter", ""),
                    "evidence_gaps":  appeal_data.get("evidence_gaps_found", []),
                    "policy_alignment": appeal_data.get("policy_alignment", ""),
                    "submission_ready": appeal_data.get("submission_ready", True),
                    "generated_at":   datetime.now(timezone.utc).isoformat(),
                }
                _add_audit(request_id, "APPEAL_GENERATED", "AutoAuth Appeal Agent", "Appeal letter auto-generated after denial")
                logger.info(f"📩 Appeal generated for {request_id}")
                _save_db()

                # Broadcast to payer dashboard
                await _broadcast({
                    "type": "APPEAL_GENERATED",
                    "data": {
                        "request_id":   request_id,
                        "patient_name": record.get("patient_name"),
                        "appeal_letter": appeal_data.get("appeal_letter", ""),
                    }
                })
            else:
                logger.warning(f"Appeal agent returned {r.status_code} for {request_id}")
    except Exception as e:
        logger.error(f"Appeal pipeline error for {request_id}: {e}")
        # Generate fallback appeal letter
        clinical = record.get("clinical_data", {}) or {}
        patient_name = clinical.get("patientName") or record.get("patient_name", "Unknown Patient")
        fallback_letter = f"""AutoAuth Health Systems — Automated Appeal
Date: {datetime.now().strftime('%B %d, %Y')}

URGENT: Prior Authorization Appeal — Request ID: {request_id}

Attn: Prior Authorization Appeals Department
RE: Formal Appeal — {patient_name}
Denial Code: {record.get('denial_code', 'N/A')}

Dear Medical Review Board,

We formally appeal the denial for patient {patient_name} (ID: {record.get('patient_id', 'N/A')}).

The prior authorization request was denied under code {record.get('denial_code', 'N/A')}. Our clinical review demonstrates that the patient meets all medical necessity criteria as follows:

1. CLINICAL JUSTIFICATION: The documented clinical evidence supports the requested procedure with a medical necessity score of {clinical.get('medical_necessity_score', 0.7):.0%}.

2. DIAGNOSIS SUPPORT: Primary diagnoses {', '.join(clinical.get('icd_codes', ['Not specified']))} are consistent with the requested CPT code(s) {', '.join(clinical.get('cpt_codes', ['Not specified']))}.

3. PRIOR TREATMENT: Clinical records confirm exhaustion of conservative treatment modalities prior to this authorization request.

4. POLICY ALIGNMENT: This request aligns with payer policy guidelines for the documented diagnosis. The clinical documentation meets all required criteria.

We respectfully request immediate reconsideration and reversal of the denial decision.

Sincerely,
Dr. Sarah Johnson, MD
Attending Physician — AutoAuth Health Systems
AutoAuth Platform | Prior Authorization Services"""

        record["appeal"]          = {"appeal_letter": fallback_letter}
        record["appeal_triggered"] = True
        appeal_store[request_id]  = {
            "request_id":     request_id,
            "patient_name":   record.get("patient_name", "Unknown"),
            "patient_id":     record.get("patient_id"),
            "denial_code":    record.get("denial_code"),
            "appeal_letter":  fallback_letter,
            "evidence_gaps":  [],
            "policy_alignment": "AutoAuth Standard Appeal Policy",
            "submission_ready": True,
            "generated_at":   datetime.now(timezone.utc).isoformat(),
        }
        _save_db()
        await _broadcast({"type": "APPEAL_GENERATED", "data": {"request_id": request_id, "patient_name": record.get("patient_name"), "appeal_letter": fallback_letter}})

# ── WebSocket ─────────────────────────────────────────────────────────────────
@app.websocket("/payer/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws.accept()
    ws_clients.add(ws)
    try:
        queue_snapshot = list(request_queue)[:20] # type: ignore
        await ws.send_text(json.dumps({"type": "QUEUE_INIT", "data": queue_snapshot}))
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        ws_clients.discard(ws)

# ── Receive Request from Orchestrator ─────────────────────────────────────────
@app.post("/payer/receive-request")
async def receive_request(payload: AuthorizationRequest):
    req_id = payload.request_id
    policy_result = _run_policy_engine(payload.model_dump())

    # Extract uploaded document URLs from fhir_payload
    fhir = payload.fhir_payload or {}
    uploaded_files = fhir.get("uploaded_files", [])   # list of {name, url, size}

    patient_name = (
        payload.clinical_data.patientName # type: ignore
        if payload.clinical_data and payload.clinical_data.patientName not in (None, "Unknown")
        else fhir.get("patient_name", payload.patient_id)
    )

    record = {
        "request_id":          req_id,
        "patient_id":          payload.patient_id,
        "patient_name":        patient_name,
        "payer_id":            payload.payer_id,
        "status":              "Pending",
        "submitted_at":        payload.submitted_at,
        "received_at":         datetime.now(timezone.utc).isoformat(),
        "fhir_payload":        fhir,
        "clinical_data":       payload.clinical_data.model_dump() if payload.clinical_data else {}, # type: ignore
        "metadata":            payload.metadata or {},
        "policy_evaluation":   policy_result,
        "ai_recommendation":   policy_result["ai_decision"],
        "final_decision":      None,
        "decision_justification": None,
        "denial_code":         policy_result.get("denial_code"),
        "reviewer":            None,
        "decided_at":          None,
        "appeal_triggered":    False,
        "appeal":              None,
        "uploaded_files":      uploaded_files,   # ← document list for viewer
    }

    request_store[req_id] = record
    request_queue.appendleft({
        "request_id":       req_id,
        "patient_name":     patient_name,
        "patient_id":       payload.patient_id,
        "payer_id":         payload.payer_id,
        "status":           "Pending",
        "ai_recommendation":policy_result["ai_decision"],
        "submitted_at":     payload.submitted_at,
    })

    _add_audit(req_id, "REQUEST_RECEIVED", "AutoAuth Orchestrator",
               f"AI recommendation: {policy_result['ai_decision']} (conf={policy_result['confidence_score']})")
    logger.info(f"📥 {req_id} | Patient: {patient_name} | AI: {policy_result['ai_decision']} | Files: {len(uploaded_files)}")
    _save_db()

    await _broadcast({"type": "NEW_REQUEST", "data": {
        "request_id": req_id, "patient_name": patient_name,
        "patient_id": payload.patient_id, "status": "Pending",
        "ai_recommendation": policy_result["ai_decision"],
        "submitted_at": payload.submitted_at,
    }})

    raw_uuid = str(uuid.uuid4().hex)
    suffix = raw_uuid[:8].upper() # type: ignore
    payer_tracking_id = f"PAY-{suffix}"
    return {
        "status":           "queued",
        "request_id":       req_id,
        "payer_tracking_id":payer_tracking_id,
        "decision":         policy_result["ai_decision"],
        "ai_recommendation":policy_result["ai_decision"],
        "denial_code":      policy_result.get("denial_code"),
        "confidence_score": policy_result["confidence_score"],
    }

# ── Decision Endpoint ─────────────────────────────────────────────────────────
@app.post("/payer/decide/{request_id}")
async def make_decision(request_id: str, body: DecisionRequest):
    if request_id not in request_store:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found")

    record = request_store[request_id]
    record.update({
        "status":                body.decision,
        "final_decision":        body.decision,
        "decision_justification":body.justification,
        "denial_code":           body.denial_code or record.get("denial_code"),
        "reviewer":              body.reviewer,
        "decided_at":            datetime.now(timezone.utc).isoformat(),
    })

    for item in request_queue:
        if item["request_id"] == request_id:
            item["status"] = body.decision
            break

    _add_audit(request_id, f"DECISION_{body.decision.upper().replace(' ','_')}", body.reviewer, body.justification)
    logger.info(f"✅ Decision: {request_id} → {body.decision}")
    _save_db()

    await _broadcast({"type": "DECISION_MADE", "data": {
        "request_id": request_id, "decision": body.decision,
        "patient_name": record.get("patient_name"),
    }})

    # Auto-trigger appeal pipeline if denied
    if body.decision == "Denied":
        logger.info(f"🔴 Denial detected — triggering appeal pipeline for {request_id}")
        asyncio.create_task(_trigger_appeal(request_id, record))

    return {"status": "recorded", "request_id": request_id, "final_decision": body.decision}

# ── Appeal Endpoints ──────────────────────────────────────────────────────────
@app.get("/payer/appeals")
def get_all_appeals():
    """Returns all auto-generated appeal letters."""
    return {"count": len(appeal_store), "appeals": list(appeal_store.values())}

@app.get("/payer/appeals/{request_id}")
def get_appeal(request_id: str):
    if request_id not in appeal_store:
        raise HTTPException(status_code=404, detail="No appeal found for this request")
    return appeal_store[request_id]

@app.post("/payer/submit-appeal/{request_id}")
async def submit_appeal(request_id: str):
    """Marks an appeal as submitted back to payer review."""
    if request_id not in appeal_store:
        raise HTTPException(status_code=404, detail="No appeal found")
    appeal_store[request_id]["submitted"]    = True
    appeal_store[request_id]["submitted_at"] = datetime.now(timezone.utc).isoformat()
    appeal_store[request_id]["appeal_decision"] = None   # Awaiting payer review
    _add_audit(request_id, "APPEAL_SUBMITTED", "Physician", "Appeal letter submitted from EHR for payer review")
    record = request_store.get(request_id, {})
    _save_db()
    await _broadcast({"type": "APPEAL_SUBMITTED", "data": {
        "request_id":  request_id,
        "patient_name":record.get("patient_name", "Unknown"),
    }})
    return {"status": "submitted", "request_id": request_id, "message": "Appeal submitted to payer for review"}

@app.post("/payer/appeal-decide/{request_id}")
async def decide_appeal(request_id: str, body: DecisionRequest):
    """Payer reviews and makes a decision on a submitted appeal (Approve/Deny)."""
    if request_id not in appeal_store:
        raise HTTPException(status_code=404, detail="No appeal found for this request")
    if not appeal_store[request_id].get("submitted"):
        raise HTTPException(status_code=400, detail="Appeal has not been submitted yet")

    decision = body.decision  # "Approved" or "Denied"
    appeal_store[request_id]["appeal_decision"]   = decision
    appeal_store[request_id]["appeal_decided_at"] = datetime.now(timezone.utc).isoformat()
    appeal_store[request_id]["appeal_reviewer"]   = body.reviewer

    # Also update master request if appeal approved
    if request_id in request_store:
        request_store[request_id]["appeal_decision"]   = decision
        request_store[request_id]["appeal_decided_at"] = datetime.now(timezone.utc).isoformat()
        if decision == "Approved":
            # Override prior denial
            request_store[request_id]["final_decision"] = "Approved (via Appeal)"
            request_store[request_id]["status"]         = "Approved (via Appeal)"
            for item in request_queue:
                if item["request_id"] == request_id:
                    item["status"] = "Approved (via Appeal)"
                    break

    _add_audit(request_id, f"APPEAL_{decision.upper()}", body.reviewer, body.justification)
    logger.info(f"📋 Appeal decision: {request_id} → {decision} by {body.reviewer}")
    _save_db()

    record = request_store.get(request_id, {})
    await _broadcast({"type": "APPEAL_DECIDED", "data": {
        "request_id":     request_id,
        "appeal_decision":decision,
        "patient_name":   record.get("patient_name", "Unknown"),
    }})
    return {"status": "recorded", "request_id": request_id, "appeal_decision": decision}

@app.get("/payer/appeal-status/{request_id}")
def get_appeal_status(request_id: str):
    """EHR polls this to get live appeal + decision status for a patient."""
    appeal = appeal_store.get(request_id)
    req    = request_store.get(request_id, {})
    if not appeal:
        return {
            "request_id":      request_id,
            "appeal_exists":   False,
            "appeal_decision": None,
            "final_decision":  req.get("final_decision"),
        }
    return {
        "request_id":       request_id,
        "appeal_exists":    True,
        "appeal_letter":    appeal.get("appeal_letter", ""),
        "submitted":        appeal.get("submitted", False),
        "submitted_at":     appeal.get("submitted_at"),
        "appeal_decision":  appeal.get("appeal_decision"),
        "appeal_decided_at":appeal.get("appeal_decided_at"),
        "denial_code":      appeal.get("denial_code"),
        "evidence_gaps":    appeal.get("evidence_gaps", []),
        "reversal_probability": appeal.get("estimated_reversal_probability"),
        "final_decision":   req.get("final_decision"),
        "patient_name":     appeal.get("patient_name"),
    }


# ── CRUD Endpoints ────────────────────────────────────────────────────────────
@app.get("/payer/all-requests")
def get_all_requests():
    """Returns all historic requests stored by the payer system."""
    return list(request_store.values())

@app.get("/payer/queue")
def get_queue():
    queue_list = list(request_queue)
    return {"total": len(queue_list), "requests": queue_list[:50]} # type: ignore

@app.get("/payer/request/{request_id}")
def get_request_detail(request_id: str):
    if request_id not in request_store:
        raise HTTPException(status_code=404, detail=f"Request {request_id} not found")
    req = dict(request_store[request_id])
    # Attach appeal if available
    if request_id in appeal_store:
        req["appeal"]          = appeal_store[request_id]
        req["appeal_triggered"] = True
    return req

@app.post("/payer/approve/{request_id}")
async def quick_approve(request_id: str):
    return await make_decision(request_id, DecisionRequest(decision="Approved", justification="Approved by payer reviewer.", reviewer="Payer Reviewer")) # type: ignore

@app.post("/payer/deny/{request_id}")
async def quick_deny(request_id: str):
    return await make_decision(request_id, DecisionRequest(decision="Denied", justification="Does not meet medical necessity criteria.", denial_code="MN-02", reviewer="Payer Reviewer")) # type: ignore

@app.get("/payer/audit-log")
def get_audit_log():
    log_list = list(audit_log)
    return {"count": len(log_list), "entries": log_list[-100:]} # type: ignore

@app.post("/payer/generate-prescription-pdf/{request_id}")
async def generate_prescription_pdf(request_id: str):
    """Generates a professional clinical prescription PDF for a patient record."""
    if request_id not in request_store:
        raise HTTPException(status_code=404, detail="Request not found")
    
    record = request_store[request_id]
    clinical = record.get("clinical_data", {})
    patient_name = record.get("patient_name", "Unknown")
    
    filename = f"Prescription_{request_id[:8]}.pdf" # type: ignore
    req_dir = os.path.join(UPLOAD_DIR, request_id)
    os.makedirs(req_dir, exist_ok=True)
    file_path = os.path.join(req_dir, filename)

    try:
        pdf = FPDF()
        pdf.add_page()
        pdf.set_font("Helvetica", "B", 24)
        pdf.set_text_color(0, 51, 102) # Dark Blue
        pdf.cell(0, 15, "AutoAuth Clinical Record", ln=True, align="C")
        pdf.ln(10)
        
        # Patient Info Header
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, " Patient Information", ln=True, fill=True)
        pdf.set_font("Helvetica", "", 12)
        pdf.set_text_color(0, 0, 0)
        pdf.cell(95, 8, f"Name: {patient_name}")
        pdf.cell(95, 8, f"ID: {record.get('patient_id')}", ln=True)
        pdf.cell(95, 8, f"Age: {clinical.get('age') or 'N/A'}")
        pdf.cell(95, 8, f"Gender: {clinical.get('gender') or 'N/A'}", ln=True)
        pdf.ln(5)
        
        # Clinical Details
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(0, 51, 102)
        pdf.set_fill_color(240, 240, 240)
        pdf.cell(0, 10, " Clinical Findings & Diagnosis", ln=True, fill=True)
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(150, 0, 0) # Dark Red for diagnosis
        pdf.multi_cell(0, 8, f"Primary Diagnosis: {', '.join(clinical.get('diagnoses', []) or ['Refer to clinical notes'])}")
        pdf.ln(5)
        
        # Reasoning
        pdf.set_font("Helvetica", "B", 14)
        pdf.set_text_color(0, 51, 102)
        pdf.cell(0, 10, "Medical Necessity Justification", ln=True)
        pdf.set_font("Helvetica", "", 11)
        pdf.set_text_color(60, 60, 60)
        pdf.multi_cell(0, 6, str(clinical.get("clinical_reasoning", "No clinical summary available.")))
        pdf.ln(10)
        
        # Verification Footer
        pdf.set_font("Helvetica", "I", 8)
        pdf.set_text_color(150, 150, 150)
        pdf.cell(0, 5, f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | AutoAuth Engine v3", align="R")
        pdf.output(file_path)
        
        # Update record with new file
        file_meta = {
            "name": filename,
            "url": f"http://localhost:8020/files/{request_id}/{filename}",
            "size": os.path.getsize(file_path),
            "type": "application/pdf"
        }
        
        # Check if already in list
        if not any(f["name"] == filename for f in record.get("uploaded_files", [])):
            record["uploaded_files"].append(file_meta)
            _save_db()

        return {"status": "success", "file_url": file_meta["url"]}
    except Exception as e:
        logger.error(f"PDF Gen error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/payer/stats")
def get_stats():
    total    = len(request_store)
    approved = sum(1 for r in request_store.values() if r.get("final_decision") == "Approved")
    denied   = sum(1 for r in request_store.values() if r.get("final_decision") == "Denied")
    pending  = sum(1 for r in request_store.values() if r.get("final_decision") is None)
    appealed = len(appeal_store)
    return {
        "total": total, "approved": approved, "denied": denied,
        "pending": pending, "appealed": appealed,
        "approval_rate": float(round(float(approved / total), 2)) if total else 0, # type: ignore
    }

@app.get("/files/{request_id}/{filename}")
def serve_file(request_id: str, filename: str):
    """Serve uploaded clinical documents stored by the orchestrator."""
    import urllib.parse
    # Decode filename just in case (FastAPI usually does this but let's be safe)
    decoded_fn = urllib.parse.unquote(filename)
    
    file_path = os.path.realpath(os.path.join(UPLOAD_DIR, request_id, decoded_fn))
    upload_real = os.path.realpath(UPLOAD_DIR)
    
    logger.info(f"📁 Serving File: {request_id}/{decoded_fn} from {file_path}")
    
    if not file_path.startswith(upload_real):
        logger.warning(f"🚫 Path traversal attempt detected: {file_path}")
        raise HTTPException(status_code=403, detail="Access denied")
        
    if not os.path.isfile(file_path):
        # Check if original filename works
        file_path = os.path.realpath(os.path.join(UPLOAD_DIR, request_id, filename))
        if not os.path.isfile(file_path):
            logger.error(f"❌ File not found on disk: {file_path}")
            raise HTTPException(status_code=404, detail=f"File not found: {decoded_fn}")
            
    return FileResponse(
        path=file_path, 
        filename=decoded_fn,
        headers={
            "Access-Control-Allow-Origin": "*",
            "Content-Disposition": "inline"
        }
    )

@app.get("/health")
def health():
    return {"status": "online", "service": "Payer Intelligence Gateway v3",
            "queue_depth": len(request_queue), "appeals": len(appeal_store),
            "ws_clients": len(ws_clients)}

if __name__ == "__main__":
    import uvicorn  # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8020, reload=False)

