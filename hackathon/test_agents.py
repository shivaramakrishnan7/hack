"""
AutoAuth Agent Test Suite
 - AST syntax check for all 8 agent/service files
 - Core import check (no compiled C extensions that conflict)
 - Optional heavy dep check
 - Live HTTP health ping
"""
import sys, ast, os, json

BASE = os.path.dirname(os.path.abspath(__file__))

AGENTS = {
    "Clinical Agent    (8000)": "clinical_agent/main.py",
    "Policy Agent      (8001)": "policy_agent/main.py",
    "Compliance Agent  (8002)": "compliance_agent/main.py",
    "Risk Agent        (8003)": "risk_agent/main.py",
    "Debate System     (8004)": "debate_system/main.py",
    "Appeal Agent      (8005)": "appeal_agent/main.py",
    "Submission Agent  (8006)": "submission_agent/main.py",
    "Orchestrator      (8010)": "orchestrator/main.py",
}

# ── 1. Syntax Check ──────────────────────────────────────────────────────────
print("=" * 62)
print("  1. SYNTAX CHECK — All Agent main.py Files")
print("=" * 62)
s_ok, s_err = [], []
for name, rel in AGENTS.items():
    full = os.path.join(BASE, rel)
    try:
        with open(full, "r", encoding="utf-8") as f:
            ast.parse(f.read())
        print(f"  [OK]     {name}")
        s_ok.append(name)
    except SyntaxError as e:
        print(f"  [ERROR]  {name} -> Line {e.lineno}: {e.msg}")
        s_err.append(name)
    except FileNotFoundError:
        print(f"  [MISSING]{name} -> {full}")
        s_err.append(name)
print(f"\n  Result: {len(s_ok)}/{len(AGENTS)} agents have valid syntax\n")

# ── 2. Core (pure-Python) Imports ────────────────────────────────────────────
print("=" * 62)
print("  2. CORE IMPORT CHECK (no compiled C extensions)")
print("=" * 62)
core_mods = [
    ("fastapi",    "FastAPI, UploadFile, File, Form, HTTPException"),
    ("pydantic",   "BaseModel, Field"),
    ("httpx",      "AsyncClient"),
    ("asyncio",    "run"),
    ("uuid",       "uuid4"),
    ("re",         "findall, compile"),
    ("logging",    "getLogger"),
    ("datetime",   "datetime"),
    ("io",         "BytesIO"),
    ("typing",     "List, Dict, Optional, Any"),
]
c_ok, c_err = [], []
for mod, items in core_mods:
    try:
        exec(f"from {mod} import {items}")
        print(f"  [OK]     {mod}")
        c_ok.append(mod)
    except Exception as e:
        print(f"  [FAIL]   {mod} -> {e}")
        c_err.append(mod)
print(f"\n  Result: {len(c_ok)}/{len(core_mods)} core modules importable\n")

# ── 3. Optional Heavy Deps ────────────────────────────────────────────────────
print("=" * 62)
print("  3. OPTIONAL HEAVY DEPENDENCIES")
print("=" * 62)
optional = [
    ("pdfplumber",    "PDF text extraction"),
    ("PIL",           "Pillow — image handling"),
    ("pytesseract",   "OCR / Tesseract binding"),
    ("cv2",           "OpenCV — image preprocessing"),
    ("celery",        "Async task queue"),
    ("redis",         "Caching / queue backend"),
    ("sqlalchemy",    "ORM / PostgreSQL"),
    ("transformers",  "HuggingFace NLP models"),
    ("spacy",         "spaCy NLP"),
    ("sentence_transformers", "Embedding models"),
]
o_ok, o_miss = [], []
for mod, desc in optional:
    try:
        import importlib
        importlib.import_module(mod)
        print(f"  [OK]     {mod:25s}  {desc}")
        o_ok.append(mod)
    except Exception:
        print(f"  [ABSENT] {mod:25s}  {desc}  (fallback used at runtime)")
        o_miss.append(mod)
print(f"\n  Result: {len(o_ok)}/{len(optional)} optional deps present\n")

# numpy / xgboost — separate check because of binary compat
print("  [numpy/xgboost — binary compat check]")
try:
    import importlib
    np_mod = importlib.import_module("numpy")
    _ = np_mod.array([1, 2, 3])
    np_ver = getattr(np_mod, "__version__", "unknown")
    print(f"  [OK]     numpy {np_ver} — functional")
    try:
        xgb_mod = importlib.import_module("xgboost")
        xgb_ver = getattr(xgb_mod, "__version__", "unknown")
        print(f"  [OK]     xgboost {xgb_ver} — functional")
    except Exception as xe:
        err_msg = str(xe)
        print(f"  [WARN]   xgboost import issue: {err_msg[0:80]} (ML uses rule fallback)") # type: ignore
except Exception as ne:
    err_msg = str(ne)
    print(f"  [WARN]   numpy issue: {err_msg[0:80]}") # type: ignore

# ── 4. Live HTTP Health Pings ─────────────────────────────────────────────────
print()
print("=" * 62)
print("  4. LIVE AGENT HEALTH CHECK (HTTP /health endpoints)")
print("=" * 62)
import urllib.request, urllib.error
HEALTH = {
    "Clinical Agent    :8000": "http://localhost:8000/health",
    "Policy Agent      :8001": "http://localhost:8001/health",
    "Compliance Agent  :8002": "http://localhost:8002/health",
    "Risk Agent        :8003": "http://localhost:8003/health",
    "Debate System     :8004": "http://localhost:8004/health",
    "Appeal Agent      :8005": "http://localhost:8005/health",
    "Submission Agent  :8006": "http://localhost:8006/health",
    "Orchestrator      :8010": "http://localhost:8010/health",
    "Payer System      :8020": "http://localhost:8020/health",
}
h_ok, h_down = [], []
for label, url in HEALTH.items():
    try:
        resp = urllib.request.urlopen(url, timeout=2)
        body = json.loads(resp.read())
        agt  = body.get("agent") or body.get("service") or "up"
        print(f"  [UP]   {label}  — agent: {agt}")
        h_ok.append(label)
    except Exception as e:
        err_msg = str(e)
        print(f"  [DOWN] {label}  — {err_msg[0:55]}") # type: ignore
    h_down.append(label)
print(f"\n  Result: {len(h_ok)}/{len(HEALTH)} agents currently running\n")

# ── 5. Feature Coverage Audit ─────────────────────────────────────────────────
print("=" * 62)
print("  5. FEATURE REQUIREMENT AUDIT")
print("=" * 62)
features = [
    ("POST /agents/clinical/process",             "clinical_agent/main.py",    "process_clinical_request"),
    ("POST /agents/policy/evaluate",              "policy_agent/main.py",      "evaluate_policy"),
    ("POST /agents/compliance/validate",          "compliance_agent/main.py",  "validate_compliance"),
    ("POST /agents/risk/evaluate",                "risk_agent/main.py",        "evaluate_risk"),
    ("POST /agents/debate/run",                   "debate_system/main.py",     "run_debate"),
    ("POST /agents/appeal/generate",              "appeal_agent/main.py",      "generate_appeal"),
    ("POST /agents/submission/transmit",          "submission_agent/main.py",  "transmit_request"),
    ("POST /orchestrator/run (pipeline hub)",     "orchestrator/main.py",      "execute_agentic_workflow"),
    ("Pydantic output schemas",                   "clinical_agent/main.py",    "ClinicalOutput"),
    ("FHIR-ready payload generation",             "compliance_agent/main.py",  "AuthorizationRequest"),
    ("Evidence blocks with confidence",           "clinical_agent/main.py",    "EvidenceBlock"),
    ("ICD-10 regex validation",                   "compliance_agent/main.py",  "icd_pattern"),
    ("CPT regex validation",                      "compliance_agent/main.py",  "cpt_pattern"),
    ("Conflict detection engine",                 "debate_system/main.py",     "_identify_conflicts"),
    ("Appeal letter generator (LLM-style)",       "appeal_agent/main.py",      "_generate_appeal_letter"),
    ("Evidence gap analyzer",                     "appeal_agent/main.py",      "_analyze_evidence_gaps"),
    ("Risk ML engine (rule-based + XGBoost sim)", "risk_agent/main.py",        "_run_risk_model"),
    ("Emergency detection (NLP keywords)",        "risk_agent/main.py",        "emergency_keywords"),
    ("Submission retry/fallback logic",           "orchestrator/main.py",      "direct_payload"),
    ("Missing document detection",                "clinical_agent/main.py",    "_find_missing_documents"),
    ("Priority classification (Routine/Urgent)",  "clinical_agent/main.py",    "priority"),
    ("OCR fallback (scanned PDF/image)",          "clinical_agent/main.py",    "_extract_text_from_bytes"),
    ("Policy step-therapy rule",                  "policy_agent/main.py",      "STEP_THERAPY_COMPLIANCE"),
    ("Audit logging (Python logger)",             "orchestrator/main.py",      "logger.info"),
    ("CORS middleware",                           "orchestrator/main.py",      "CORSMiddleware"),
    ("Async HTTP calls via httpx",                "orchestrator/main.py",      "httpx.AsyncClient"),
    ("Appeal auto-trigger on Denial",             "orchestrator/main.py",      "appeal_triggered"),
    ("Payer tracking ID tracking",                "submission_agent/main.py",  "payer_tracking_id"),
]

f_ok, f_miss = [], []
for feat, rel, token in features:
    fp = os.path.join(BASE, rel)
    try:
        with open(fp, "r", encoding="utf-8") as f:
            src = f.read()
        if token in src:
            print(f"  [YES] {feat}")
            f_ok.append(feat)
        else:
            print(f"  [NO]  {feat}  (token '{token}' not found in {rel})")
            f_miss.append(feat)
    except Exception as e:
        print(f"  [ERR] {feat} -> {e}")
        f_miss.append(feat)

print(f"\n  Result: {len(f_ok)}/{len(features)} required features implemented\n")

# ── 6. Final Summary ──────────────────────────────────────────────────────────
print("=" * 62)
print("  FINAL SUMMARY")
print("=" * 62)
print(f"  Syntax  check : {len(s_ok)}/{len(AGENTS)} agents OK")
print(f"  Core imports  : {len(c_ok)}/{len(core_mods)} modules OK")
print(f"  Optional deps : {len(o_ok)}/{len(optional)} present (rest use fallback)")
print(f"  Live services : {len(h_ok)}/{len(HEALTH)} currently running")
print(f"  Feature audit : {len(f_ok)}/{len(features)} features implemented")
total = len(s_ok) + len(c_ok) + len(f_ok)
total_max = len(AGENTS) + len(core_mods) + len(features)
pct = int(100 * total / total_max)
print(f"\n  Overall Score : {total}/{total_max} ({pct}%)")
if h_down:
    print(f"\n  NOTE: {len(h_down)} service(s) are not running.")
    print("  To start all: run start_all_services.ps1")
print("=" * 62)
