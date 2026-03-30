# AutoAuth Clinical Justification Agent

A production-grade Clinical Intelligence layer for AutoAuth, responsible for transforming clinical patient data from FHIR and unstructured clinical documents into structured medical evidence and justification for prior-authorization.

## Core Features

- **FHIR Ingestion Layer**: Asynchronously processes Patient, Encounter, Condition, and Medication resources.
- **Multi-modal Document Processing**: Supports native PDFs and scanned clinical documents via **Tesseract OCR with OpenCV preprocessing** (denoising, adaptive thresholding).
- **Clinical NLP Pipeline**: Uses **MedSpaCy** and `en_core_sci_sm` for extraction of clinical entities (diagnoses, symptoms, medications, procedures), section parsing (HPI, Assessment, Plan), and temporal reasoning to determine illness duration to support prior-auth criteria.
- **Intelligence & Concept Linking**:
    - **Medical Concept Normalization**: Leverages **FAISS** with **Bio-ClinicalBERT embeddings** to map extracted clinical terms to standardized **ICD-10** and **CPT** codes with confidence scoring.
    - **Evidence Intelligence**: Automatically tags and ranks evidence blocks for diagnosis support, severity proof, and step-therapy compliance.
- **Medical Necessity Engine**: Custom NECESS-Score algorithm + LLM-based reasoning for prior-auth justification.
- **Care-First Escalation & Prioritization Module**: Real-time risk scoring (Routine, Urgent, Emergency, Critical) based on vital abnormalities and critical keyword detection from the context buffer.
- **Async Processing & Scalability**: Built with **FastAPI**, **Celery**, and **Redis** for production-level throughput and asynchronous job handling.
- **Audit Logging & Quality Control**: Integrated OCR confidence tracking, contradiction detection, and missing documentation flags.

## Project Structure

```bash
clinical_agent/
├── api/             # FastAPI endpoints
├── core/            # Config, Schemas, Base settings
├── processing/      # Document processing (PDF, OCR)
├── nlp/             # medspacy/scispacy NLP pipeline
├── linking/         # UMLS, ICD-10/CPT linking via FAISS
├── engines/         # Medical Necessity and Evidence logic
├── prioritization/  # Escalation and risk assessment
├── tasks/           # Celery Task orchestration
└── utils/           # Shared utility functions
```

## Setup & Execution

### Prerequisites
- Docker & Docker-Compose
- Tesseract-OCR (if running locally without Docker)

### Running via Docker
```bash
docker-compose up --build
```

### Local Development
1. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Start the FastAPI server:
   ```bash
   uvicorn clinical_agent.main:app --reload
   ```
3. Start the Celery worker:
   ```bash
   celery -A clinical_agent.worker.celery_app worker --loglevel=info
   ```

## Production Readiness
For production-grade deployments, integrate Sentry for error tracking, Prometheus/Grafana for monitoring, and verify the UMLS API integration for live concept normalization.

## To run the project 
To run the full AutoAuth platform, follow the steps below. The system is designed to run in three main layers: the AI Backend Agents, the Provider EHR Dashboard, and the Payer Intelligence Dashboard.

🚀 Option 1: Unified One-Click Startup (Recommended)
I have created a dedicated script to launch all 11 system components (9 backend services + 2 frontends) simultaneously.

Open PowerShell in the root directory: c:\Users\shiva\OneDrive\Desktop\hackathon
Run the following command:
powershell
.\start_all_services.ps1
📂 Option 2: Manual Commands (Separated Terminals)
If you prefer to run them separately to see individual logs, use these commands:

1. High-Precision AI Backend (9 Services)
This starts all 7 agents, the Orchestrator (port 8010), and the Payer System (port 8020).

Command:
powershell
python -m clinical_agent.main
python -m policy_agent.main
python -m compliance_agent.main
python -m risk_agent.main
python -m debate_system.main
python -m appeal_agent.main
python -m submission_agent.main
python -m payer_system.main
python -m orchestrator.main

2. Provider EHR Dashboard (New Authorization Requests)
This is where you submit clinical data and upload handwritten or scanned documents.

Command:
powershell
cd ehr_frontend
npm run dev
Link: http://localhost:5173

3. Payer Intelligence Dashboard (Insurance Side)
This is where the insurance reviewer sees the autonomous AI recommendations and the final FHIR payload.

Command:
powershell
cd payer_frontend
npm run dev
Link: http://localhost:5174
💡 Quick Summary of Ports & Links
🏥 EHR Dashboard (Provider): http://localhost:5173
🏢 Payer Dashboard (Insurance): http://localhost:5174
⚙️ Orchestrator API: http://localhost:8010
🤖 Clinical Agent: http://localhost:8000 (OCR/NLP Powerhouse)