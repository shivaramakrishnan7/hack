# AutoAuth Appeal & Recovery System

A sophisticated post-denial intelligence suite that automatically identifies clinical evidence gaps, maps payer policies via semantic search, and generates professional, physician-like appeal letters.

## Intelligent Backend Workflow

1.  **Payer Decision Ingestion**: Automatically triggers upon receiving a "Denied" status from the payer system via `POST /api/payer/decision`.
2.  **Denial Reason Extraction**: 
    - Uses NLP pattern matching to classify rejections into categories like **Medical Necessity**, **Incomplete Documentation**, or **Step Therapy Failure**.
    - Identifies specific missing clinical elements from unstructured rejection text.
3.  **Evidence Gap Analysis**: 
    - Performs a logic comparison between the original clinical submission and the denial reasoning to locate the exact "Point of Failure" in the medical justification.
4.  **Semantic Policy Clause Mapping**: 
    - Simulates a **RAG (Retrieval-Augmented Generation)** loop using FAISS or Pinecone to retrieve the exact payer guideline clauses referenced in the denial.
5.  **Autonomous Transition to LLM Generation**: 
    - Synthesizes the denial context, the identified clinical gaps, and the retrieved policy clauses into a fully structured, human-like medical appeal letter suitable for insurance re-review.

## Professional Medical Appeal Format

The generated letters follow a strict healthcare template:
- **Header**: Formal date, payer address, and unique request ID.
- **Subject**: Explicit denial reference with classification codes.
- **Body**: Natural physician-like logic that aligns patient presentation with specific payer policy clauses.
- **Evidence Cross-Reference**: Clear, bulleted list of previously "missing" or "insufficient" clinical data now clearly justifed.
- **Closing**: Professional medical salutation and signature ready for provider review.

## Frontend appeals Dashboard (React)

- **Simplified Case View**: Lists all "Denied" cases with their respective rejection codes.
- **LLM Preview Panel**: Allows clinical staff to review the AI-generated appeal draft in a rich text editor before submission.
- **Electronic Response Dispatcher**: Transmits the finalized appeal directly back to the payer via **FHIR DocumentReference** or a secure API channel.

## Project Structure

```bash
appeal_agent/
├── core/             # Case tracking and denial schemas
├── engine/           
│   ├── denial_extractor.py  # NLP-based rejection parsing
│   ├── gap_analyzer.py      # Logic for clinical failure detection
│   └── letter_generator.py  # LLM-powered medical appeal drafting
└── main.py           # Backend orchestrator & ingestion controller

appeal_frontend/      # React dashboard for clinical review & submission
```

## Running the Appeal System

1. Install requirements:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI backend (listening on port 8006):
   ```bash
   python -m appeal_agent.main
   ```
3. Integrate with the React frontend using the `AppealsDashboard` component.
