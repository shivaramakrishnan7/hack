# AutoAuth Multi-Agent Debate System

The central intelligence orchestrator of the AutoAuth platform, coordinating four specialized AI agents to perform collaborative reasoning and consensus-based healthcare prior authorization optimization.

## Core Agents Orchestrated

1.  **Clinical Justification Agent**: Validates medical necessity and extracts clinical evidence.
2.  **Policy Interpretation Agent**: Performs deterministic and semantic retrieval of payer policies.
3.  **Compliance Validation Agent**: Ensures FHIR R4 interoperability and structural completeness.
4.  **Risk Intelligence Agent**: Computes approval probability and identifies emergency fast-track indicators.

## Debate Logic & Reasoning Framework

- **Parallel Analysis**: Uses Python's `asyncio` to execute all four agents concurrently, reducing overall latency and ensuring each agent analyzes the clinical input independently.
- **Cross-Agent Conflict Detection**: Implements a dedicated engine to identify logical discrepancies across agents, such as:
    - **Duration Mismatch**: Disagreement between clinical evidence and policy duration requirements.
    - **Confidence Paradox**: Low policy compliance alongside high risk-based approval probability.
    - **Registry Conflict**: ICD-10/CPT coding mismatches across clinical and compliance layers.
- **Iterative Refinement (Debate Loop)**: Simulates a multi-round reasoning process where initial findings are re-evaluated based on conflicts, allowing the system to converge toward a stable decision.
- **Consensus Synthesis**: Aggregates normalized scores from necessity, policy, and risk agents to produce a final **Submission Status** (Ready, Needs Improvement, Hold, or Fast-Track).
- **Consensus-Based Decision Optimization**: Identifies and prioritizes life-critical cases via the **Decision Optimization Layer**, marked for fast-track submission.

## Project Structure

```bash
debate_system/
├── core/             # Unified Pydantic input/output schemas
├── clients/          # Async HTTP client orchestrator for microservices
├── orchestrator/     
│   ├── conflict_engine.py  # Cross-agent validation & inconsistency logic
│   └── consensus_engine.py  # Convergent decision aggregator
├── api/              # FastAPI endpoint gateway
└── main.py           # Multi-agent orchestrator & logic aggregator
```

## Running the Debate System

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server (listening on port 8004):
   ```bash
   python -m debate_system.main
   ```

## Example API Request

```json
POST /agents/debate/run
{
    "request_id": "REQ-B102",
    "patient_id": "P556",
    "icd_codes": ["M23.22"],
    "cpt_codes": ["29881"],
    "illness_duration_days": 10,
    "treatment_history": [],
    "clinical_evidence": "Moderate knee pain noted for 10 days.",
    "provider_info": { "npi": "12345", "name": "Dr. Lee" }
}
```
This triggers a debate where the **Policy Agent** identifies a duration failure (requires 90 days), and the **Consensus Engine** marks the request as **`Needs Improvement`** with a recommendation to "Enhance clinical evidence."
