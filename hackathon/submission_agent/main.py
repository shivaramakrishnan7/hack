"""
AUTOAUTH SUBMISSION AGENT v2 — Production Grade
• Receives enriched FHIR payload (with patient_name, icd/cpt, clinical_reasoning)
• Transmits full patient demographic + clinical data to Payer Gateway
• Returns payer tracking ID, decision, and denial code
"""
import logging
import uuid
from typing import Dict, Optional

from fastapi import FastAPI, HTTPException  # type: ignore
from fastapi.middleware.cors import CORSMiddleware  # type: ignore
from pydantic import BaseModel, Field  # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("submission.agent")

app = FastAPI(title="AutoAuth Submission Agent v2")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class SubmissionInput(BaseModel):
    request_id:    str
    patient_id:    str
    fhir_payload:  Dict
    payer_endpoint: str = "http://localhost:8020/payer/receive-request"
    auth_token:    Optional[str] = "MOCK_OAUTH2_TOKEN"


class SubmissionOutput(BaseModel):
    submission_id:     str = Field(default_factory=lambda: str(uuid.uuid4()))
    payer_tracking_id: str
    status:            str
    transmission_format: str = "FHIR_REST_R4"
    payer_response:    Dict


async def _transmit(data: SubmissionInput) -> Dict:
    import httpx  # type: ignore

    fhir = data.fhir_payload

    # Build a rich payer payload including all patient demographics
    # The fhir_payload from the orchestrator already carries these fields
    payer_payload = {
        "request_id":  data.request_id,
        "patient_id":  data.patient_id,
        "payer_id":    "BLUE_CROSS",
        "fhir_payload": fhir,
        "clinical_data": {
            "patientName":            fhir.get("patient_name", "Unknown"),
            "age":                    fhir.get("age"),
            "gender":                 fhir.get("gender"),
            "icd_codes":              fhir.get("icd_codes", []),
            "cpt_codes":              fhir.get("cpt_codes", []),
            "diagnoses":              fhir.get("diagnoses", []),
            "symptoms":               fhir.get("symptoms", ""),
            "clinical_reasoning":     fhir.get("clinical_reasoning", ""),
            "evidence_blocks":        fhir.get("evidence_blocks", []),
            "care_priority":          fhir.get("care_priority", "Routine"),
            "medical_necessity_score": fhir.get("medical_necessity_score", 0.75),
        }
    }

    try:
        headers = {
            "Authorization": f"Bearer {data.auth_token}",
            "Content-Type": "application/json",
            "X-AutoAuth-Request-ID": data.request_id
        }
        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(data.payer_endpoint, json=payer_payload, headers=headers)
            if r.status_code == 200:
                return r.json()
            logger.warning(f"Payer returned {r.status_code}: {r.text[:200]}")
            return {"status": "error", "message": f"Payer HTTP {r.status_code}: {r.text[:200]}"}
    except Exception as e:
        return {"status": "error", "message": str(e)}


@app.post("/agents/submission/transmit", response_model=SubmissionOutput)
async def transmit_request(payload: SubmissionInput):
    logger.info(f"📤 Submitting {payload.request_id} to {payload.payer_endpoint}")
    resp = await _transmit(payload)

    if resp.get("status") == "error":
        raise HTTPException(status_code=502, detail=resp["message"])

    return SubmissionOutput(
        payer_tracking_id=resp.get("payer_tracking_id", f"PAY-{uuid.uuid4().hex[:8].upper()}"),
        status="Payer_Received",
        payer_response=resp
    )


@app.get("/health")
def health():
    return {"status": "up", "agent": "submission_v2"}


if __name__ == "__main__":
    import uvicorn  # type: ignore
    uvicorn.run(app, host="0.0.0.0", port=8006, reload=False)
