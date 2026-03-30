# AutoAuth Policy Interpretation Agent

A modular backend service providing the secondary intelligence layer for prior authorization evaluation. It validates patient clinical data against payer-specific policy rules using a hybrid deterministic and semantic retrieval (RAG) approach.

## Key Features

- **Hybrid Rule Engine**: Combines **deterministic JSON rules** for step-by-step validation (CPT-to-ICD, medical necessity, step-therapy, etc.) with **semantic retrieval** using **FAISS** to identify the most relevant policy context.
- **Multilayer Validation**:
    1.  **CPT-to-ICD Mapping**: Ensures clinical indication matches the requested procedure.
    2.  **Medical Necessity**: Validates duration of illness, severity indicators, and frequency.
    3.  **Step-Therapy**: Confirms required prior treatments (e.g., PT, NSAIDs) have been attempted.
    4.  **Contraindication Checks**: Identifies unsafe conditions (e.g., active infection) that prevent authorization.
    5.  **Demographics**: Enforces age and gender-specific policy constraints.
- **LLM Reasoning Layer**: Integrates a transformer-based reasoning layer to generate human-readable explanations summarizing the deterministic findings.
- **Audit & Compliance**: Built-in audit tracking for every decision step, with detailed pass/fail status for each individual policy clause.

## Project Structure

```bash
policy_agent/
├── api/             # FastAPI endpoint definitions
├── core/            # Pydantic schemas and shared models
├── engine/          # Deterministic Rule Engine logic
├── retrieval/       # FAISS-based RAG for policy lookup
├── llm/             # Reasoning and explanation synthesis
├── data/            # Local policy knowledge base (JSON registry)
├── utils/           # Logging and audit utilities 
└── main.py          # Entry point for the Policy Agent
```

## Running the Agent

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (listening on port 8001):
   ```bash
   python -m policy_agent.main
   ```

## Example API Request

```json
POST /api/v1/evaluate
{
    "patient_id": "PAT-12345",
    "icd_codes": ["M54.5"],
    "cpt_codes": ["72148"],
    "age": 45,
    "gender": "Female",
    "treatment_history": [
        {"name": "Physical Therapy", "date": "2023-01-10"},
        {"name": "NSAIDs", "date": "2023-01-15"}
    ],
    "illness_duration_days": 50,
    "supporting_evidence": ["Lumbar pain documented for 7 weeks."]
}
```
This request evaluates an MRI Lumbar Spine (72148) for a 45-year-old patient with 50 days of back pain, matching the medical necessity criteria in the policy registry.
