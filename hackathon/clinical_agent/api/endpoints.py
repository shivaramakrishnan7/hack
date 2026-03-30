from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, BackgroundTasks
from typing import List, Optional, Dict, Any
import os
import uuid
import datetime
import json

from ..core.schemas import ClinicalProcessOutput, FHIRIngestionRequest, PriorityLevel
from ..tasks.process_task import process_clinical_request
from ..core.config import settings

router = APIRouter()

@router.post("/process", response_model=ClinicalProcessOutput)
async def process_clinical_data(
    fhir_data: Optional[str] = Form(None),
    files: Optional[List[UploadFile]] = File(None),
    priority: Optional[PriorityLevel] = PriorityLevel.ROUTINE
):
    """
    Main entry point for clinical data ingestion and processing.
    Handles FHIR resource ingestion and unstructured document uploads.
    """
    request_id = str(uuid.uuid4())
    clinical_payload = {}
    
    # 1. Store files temporarily for processing
    stored_file_paths = []
    if files:
        for file in files:
            file_path = f"data/uploads/{request_id}_{file.filename}"
            # Ensure directory exists
            os.makedirs(os.path.dirname(file_path), exist_ok=True)
            with open(file_path, "wb") as f:
                f.write(await file.read())
            stored_file_paths.append(file_path)

    # 2. Parse FHIR data if provided
    fhir_payload = {}
    if fhir_data:
        try:
            fhir_payload = json.loads(fhir_data)
        except json.JSONDecodeError:
            raise HTTPException(status_code=400, detail="Invalid FHIR JSON data")

    # 3. Queue task for asynchronous processing via Celery
    # In a real async scenario, we might trigger the task here and return a job handle.
    # For now, we'll implement a simplified synchronous trigger for the task or use background tasks.
    
    # In this implementation, we simulate the output structure as requested.
    # The actual heavy lifting will happen in process_clinical_request
    
    result = await process_clinical_request(
        request_id=request_id,
        fhir_payload=fhir_payload,
        file_paths=stored_file_paths,
        priority=priority
    )
    
    return result

import os
