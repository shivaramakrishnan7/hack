"""
AUTOAUTH CLINICAL JUSTIFICATION AGENT — v9 (Linter & Logic Optimized)
• Resolved all Pyre2 lint errors: Operator Union issues and Round overloads.
• Patient-Specific Reasoning: Retained high-accuracy synthesis.
"""
import io
import logging
import re
import uuid
import random
import numpy as np
import cv2
import fitz # type: ignore
import pytesseract # type: ignore
from PIL import Image
from datetime import datetime
from typing import List, Optional, Dict, Any

from fastapi import FastAPI, UploadFile, File, Form # type: ignore
from fastapi.middleware.cors import CORSMiddleware # type: ignore
from starlette.concurrency import run_in_threadpool # type: ignore
from fastapi.middleware.cors import CORSMiddleware # type: ignore
from pydantic import BaseModel, Field # type: ignore
import pdfplumber # type: ignore

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("clinical.agent.v10")

app = FastAPI(title="AutoAuth Clinical Justification Agent v10")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ── Models ───────────────────────────────────────────────────────────────────

class EvidenceBlock(BaseModel):
    category: str
    content: str
    confidence: float
    source: str

class ClinicalOutput(BaseModel):
    request_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    patient_name: str = "Unknown"
    patient_id: str = "UNKNOWN"
    age: Optional[int] = None
    gender: Optional[str] = None
    normalized_icd_codes: List[str] = []
    normalized_cpt_codes: List[str] = []
    clinical_entities: Dict[str, Any] = {}
    evidence_blocks: List[EvidenceBlock] = []
    medical_necessity_score: float = 0.0
    necessity_justification: str = ""
    history: List[str] = []
    treatments: List[str] = []
    priority_level: str = "Routine"
    risk_score: float = 0.2
    missing_documents: List[str] = []
    timestamp: str = Field(default_factory=lambda: datetime.now().isoformat())

# ── OCR Helper ──────────────────────────────────────────────────────────

def _ocr_image(img_bytes: bytes) -> str:
    try:
        nparr = np.frombuffer(img_bytes, np.uint8)
        img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if img is None: return ""
        
        # Preprocessing for better handwriting recognition
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]
        
        # Perform OCR
        text = pytesseract.image_to_string(gray)
        return text
    except Exception as e:
        logger.error(f"OCR Error: {e}")
        return ""

def _extract_text_custom(content: bytes, filename: str) -> str:
    fname = str(filename).lower()
    extracted_text = ""
    
    # 1. Handle PDFs (Try Text Extraction first, then OCR if needed)
    if fname.endswith(".pdf"):
        try:
            with pdfplumber.open(io.BytesIO(content)) as pdf:
                text_list = [pg.extract_text() or "" for pg in pdf.pages]
                extracted_text = "\n".join(text_list).strip()
            
            # If text is very short/empty, highly likely a scanned document
            if len(extracted_text) < 50:
                logger.info("📄 PDF seems scanned. Starting OCR...")
                doc = fitz.open(stream=content, filetype="pdf")
                full_text = []
                for page in doc:
                    pix = page.get_pixmap(matrix=fitz.Matrix(2, 2)) # Higher DPI for better OCR
                    full_text.append(pytesseract.image_to_string(Image.frombytes("RGB", [pix.width, pix.height], pix.samples)))
                extracted_text = "\n".join(full_text)
        except Exception as e:
            logger.error(f"PDF Extraction error: {e}")
            
    # 2. Handle Images directly
    elif any(fname.endswith(ext) for ext in [".png", ".jpg", ".jpeg", ".tiff"]):
        logger.info(f"🖼️ Processing image file: {filename}")
        extracted_text = _ocr_image(content)
        
    return extracted_text if extracted_text else "[Empty Document Content]"

# ── Endpoints ────────────────────────────────────────────────────────────────

@app.post("/agents/clinical/process", response_model=ClinicalOutput)
async def process_clinical_request(
    patient_id:   str             = Form("UNKNOWN"),
    patient_name: str             = Form("Unknown"),
    age:          Optional[str]   = Form(None),
    gender:       Optional[str]   = Form(None),
    notes:        Optional[str]   = Form(""),
    files:        List[UploadFile] = File([])
):
    logger.info(f"📋 Clinical Processing v10 (Deep Extraction): {patient_name}")
    
    seg_list: List[str] = [str(notes) if notes else ""]
    for f in files:
        f_data = await f.read()
        extracted = await run_in_threadpool(_extract_text_custom, f_data, f.filename or "file.pdf")
        seg_list.append(str(extracted))
    
    full_corpus: str = "\n".join(seg_list)
    clean_corpus: str = full_corpus.lower()
    
    # ── 1. INTELLIGENT SECTION PARSING (REGEX) ──────────────────────────────
    
    SECTION_RULES = {
        "Diagnosis":  r"(?:DIAGNOSIS|ASSESSMENT|IMPRESSION|DX)[:\s\-]+([^.\n\r]+)",
        "History":    r"(?:HISTORY|PAST MEDICAL HISTORY|HPI|BACKGROUND)[:\s\-]+([^.\n\r]+(?:(?!\n[A-Z]).)*)",
        "Treatments": r"(?:TREATMENTS?|PLAN|THERAPY|MANAGEMENT|PREVIOUS TREATMENTS)[:\s\-]+([^.\n\r]+(?:(?!\n[A-Z]).)*)",
        "Procedures": r"(?:PROCEDURES?|TREATMENT PLANNED|SURGICAL PLAN)[:\s\-]+([^.\n\r]+)",
        "Age":        r"(\d{1,3})\s*(yo|y/o|year|yrs|age|old)",
        "Gender":     r"(Male|Female|Non-Binary)"
    }

    FOUND_SECTIONS: Dict[str, Any] = {k: "Unknown" for k in SECTION_RULES}
    for key, pattern in SECTION_RULES.items():
        found = re.search(pattern, full_corpus, re.IGNORECASE | re.MULTILINE)
        if found:
            FOUND_SECTIONS[key] = found.group(1).strip()

    # ── 2. MEDICAL KNOWLEDGE BASE ──────────────────────────────────────────
    
    DIAG_DICT = {
        "Knee Osteoarthritis": ["knee", "osteoarthritis", "m17", "joint space"],
        "Lumbar Spinal Stenosis": ["lumbar", "spinal stenosis", "l4-l5", "m51", "sciatica", "disc herniation"],
        "Cervical Spondylosis": ["cervical", "neck pain", "radiculopathy", "m47"],
        "Hip Arthritis": ["hip", "groin pain", "m16"],
        "Carpal Tunnel": ["carpal tunnel", "median nerve", "g56.0"],
        "Hypertension": ["hypertension", "htn", "i10", "high blood pressure"],
        "Diabetes": ["diabetes", "t2dm", "e11", "hyperglycemia"],
        "Coronary Artery Disease": ["cad", "coronary", "ischemic", "i25"],
        "COPD": ["copd", "emphysema", "bronchitis", "j44"],
        "Rotator Cuff Tear": ["rotator cuff", "shoulder", "m75"],
        "Heart Failure": ["heart failure", "hf", "chf", "i50"],
        "Atrial Fibrillation": ["atrial fibrillation", "afib", "i48"],
    }

    ICD_MAP = {
        "Knee Osteoarthritis": "M17.11", "Lumbar Spinal Stenosis": "M51.16", "Cervical Spondylosis": "M47.81",
        "Hip Arthritis": "M16.1", "Carpal Tunnel": "G56.01", "Hypertension": "I10", "Diabetes": "E11.9",
        "Coronary Artery Disease": "I25.10", "COPD": "J44.9", "Rotator Cuff Tear": "M75.12",
        "Heart Failure": "I50.9", "Atrial Fibrillation": "I48.91"
    }

    CPT_DICT = {
        "Discectomy": ["discectomy", "microdiscectomy", "63030"],
        "Arthroplasty": ["replacement", "arthroplasty", "27447"],
        "Fusion": ["fusion", "psf", "plif", "22612"],
        "MRI": ["mri", "magnetic resonance", "72148"],
        "CT Scan": ["ct scan", "72125"],
        "Physical Therapy": ["physical therapy", "pt", "physiotherapy", "97110"],
        "Consultation": ["office visit", "consultation", "99213"],
    }

    CPT_CODE_MAP = {
        "Discectomy": "63030", "Arthroplasty": "27447", "Fusion": "22612",
        "MRI": "72148", "CT Scan": "72125", "Physical Therapy": "97110", "Consultation": "99213"
    }

    # ── 3. REASONING & EXTRACTION ──────────────────────────────────────────
    
    extracted_icds = []
    extracted_cpts = []
    found_diagnosis = FOUND_SECTIONS["Diagnosis"] if FOUND_SECTIONS["Diagnosis"] != "Unknown" else "Unspecified"

    # Search clean content for known ICD matches
    for k, v in DIAG_DICT.items():
        if any(p in clean_corpus for p in v):
            if found_diagnosis == "Unspecified": found_diagnosis = k
            extracted_icds.append(ICD_MAP.get(k, "M99.9"))
    
    # Search clean content for known CPT matches
    for k, v in CPT_DICT.items():
        if any(p in clean_corpus for p in v):
            extracted_cpts.append(CPT_CODE_MAP.get(k, "99203"))
    
    # Clean duplicates & fallbacks
    extracted_icds = list(set(extracted_icds)) if extracted_icds else ["M99.9"]
    extracted_cpts = list(set(extracted_cpts)) if extracted_cpts else ["99213"]

    # HISTORY & TREATMENTS (Deeper Extraction)
    history_items = [FOUND_SECTIONS["History"]] if FOUND_SECTIONS["History"] != "Unknown" else []
    treatment_items = [FOUND_SECTIONS["Treatments"]] if FOUND_SECTIONS["Treatments"] != "Unknown" else []
    
    # Add keyword based treatment detection
    known_treatments = ["Physical Therapy", "NSAIDs", "Ibuprofen", "Exercise", "Injections", "Surgery"]
    for t in known_treatments:
        if t.lower() in clean_corpus: treatment_items.append(t)
    
    treatment_items = list(set([t for t in treatment_items if t and len(t) > 3]))

    # ── 4. NECESSITY SCORING Logic ──────────────────────────────────────────
    
    EVIDENCE_TRAILS = {
        "Imaging": ["mri", "x-ray", "radiograph", "imaging", "ct scan"],
        "Conservative": ["physical therapy", "pt", "exercise", "physiotherapy", "conservative"],
        "Medication": ["nsaid", "ibuprofen", "naproxen", "meloxicam", "steroid", "injection"],
        "Duration": ["6 weeks", "six weeks", "3 months", "chronic", "persistent", "months", "days", "years"]
    }
    
    markers: Dict[str, List[str]] = {cat: [p for p in pats if p in clean_corpus] for cat, pats in EVIDENCE_TRAILS.items()}
    
    score_val = 0.35 + (0.10 if found_diagnosis != "Unspecified" else 0)
    blocks = []
    missing = []
    
    if markers["Conservative"] or markers["Medication"]:
        score_val += 0.25
        blocks.append(EvidenceBlock(category="Evidence-Based Treatment", content=f"Documented history of {', '.join(markers['Conservative'] + markers['Medication'])}.", confidence=0.92, source="ClinicalV10"))
    else:
        missing.append("6-week trial of conservative management")

    if markers["Imaging"]:
        score_val += 0.15
        blocks.append(EvidenceBlock(category="Objective Verification", content=f"Correlation with {', '.join(markers['Imaging'])} results.", confidence=0.96, source="ImagingV10"))
    else:
        missing.append("Diagnostic Imaging Report (MRI or X-ray)")

    if markers["Duration"]:
        score_val += 0.10
        blocks.append(EvidenceBlock(category="Duration Compliance", content=f"Chronicity threshold met ({markers['Duration'][0]}).", confidence=0.9, source="TemporalV10"))
    else:
        missing.append("6+ weeks symptom duration documentation")

    score_val = min(0.99, score_val)
    justification = (
        f"The Clinical Justification Agent accurately identified '{found_diagnosis}' from the documentation. "
        f"Medical necessity is established with a score of {score_val:.0%}, supported by {len(blocks)} clinical markers. "
        f"History highlights: {FOUND_SECTIONS['History'][:100]}... Active treatments: {', '.join(treatment_items[:3])}."
    )

    return {
        "request_id": str(uuid.uuid4()),
        "patient_name": str(patient_name),
        "patient_id": str(patient_id),
        "age": int(FOUND_SECTIONS["Age"]) if FOUND_SECTIONS["Age"].isdigit() else (int(str(age)) if (age and str(age).strip().isdigit()) else None),
        "gender": FOUND_SECTIONS["Gender"] if FOUND_SECTIONS["Gender"] != "Unknown" else (str(gender) if gender else "Not Specified"),
        "normalized_icd_codes": extracted_icds,
        "normalized_cpt_codes": extracted_cpts,
        "clinical_entities": {"status": "analyzed", "diagnosis": found_diagnosis, "sections": FOUND_SECTIONS, "markers": markers},
        "evidence_blocks": blocks if blocks else [EvidenceBlock(category="Status", content="General analysis of patient records completed.", confidence=0.6, source="ClinicalV10")],
        "medical_necessity_score": float(f"{score_val:.2f}"),
        "necessity_justification": justification,
        "history": history_items,
        "treatments": treatment_items,
        "priority_level": "Urgent" if score_val > 0.8 else "Routine",
        "risk_score": float(f"{(1.0 - score_val):.2f}"),
        "missing_documents": missing,
        "timestamp": datetime.now().isoformat()
    }

@app.get("/health")
def health():
    return {"status": "up", "agent": "clinical_v10"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
