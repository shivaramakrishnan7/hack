# AutoAuth Risk Intelligence Agent

A backend-driven decision-support layer for the AutoAuth system, focused on predicting and mitigating prior authorization rejection risks by combining feature engineering, machine learning classification, and clinical NLP.

## Key Features

- **Backend-Driven Evaluation**: All heavy lifting (ML, NLP, heuristics) occurs on the server-side, only exposing actionable insights to the frontend "Risk Summary Panel".
- **Advanced Feature Engineering**: Utilizes **Pandas and NumPy** to derive critical features such as:
    - **Policy Match Score**: Quantitative mapping against payer rules.
    - **Duration Gap**: Differential analysis of illness persistence.
    - **Treatment Compliance**: Verification of conservative therapy benchmarks.
    - **Evidence Completeness**: Weighted analysis of clinical documentation depth.
- **Hybrid Risk Scoring**: Combines **rule-based logic** with a simulated **XGBoost/LightGBM** classification to produce an **Approval Probability Score** and risk tier (Low, Medium, High).
- **Clinical Emergency Detection (NLP)**: Employs **specialized clinical NLP models (spaCy/Transformers)** to identify life-critical indicators (stroke, cardiac events, trauma), automatically triggering a **Fast-Track Priority Flag**.
- **Actionable Frontend Summary**: Designed for direct React UI consumption, returning summarized bullet insights and recommended actions (e.g., "Add supporting documentation").
- **Audit & Training Support**: Every prediction and its associated feature vector is stored with a unique `audit_id` for downstream model refinement and regulatory compliance.

## Project Structure

```bash
risk_agent/
├── core/             # Pydantic input/output schemas
├── engine/           
│   ├── risk_scorer.py       # Feature engineering & ML scoring logic
│   └── emergency_detector.py # NLP-based emergency condition scanning
├── api/              # FastAPI endpoint routing
└── main.py           # Backend orchestrator & entry point
```

## Running the Agent

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (listening on port 8003):
   ```bash
   python -m risk_agent.main
   ```

## Example API Request

```json
POST /risk/evaluate
{
    "patient_id": "P0991",
    "icd_codes": ["M54.5"],
    "cpt_codes": ["72148"],
    "illness_duration_days": 15,
    "treatment_history": [
        {"name": "Rest", "date": "2023-01-01"}
    ],
    "clinical_evidence": "Patient with moderate back pain for 2 weeks. No prior therapy attempted.",
    "policy_match_count": 1,
    "policy_fail_count": 3
}
```
This request will trigger a **High Risk** evaluation due to the short duration (15 days vs. typical 42-day requirement) and lack of treatment history, recommending that the user "Enhance Evidence" before submission.
