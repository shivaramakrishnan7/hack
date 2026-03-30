import os
from pydantic import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    REDIS_URL: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    CELERY_BROKER_URL: str = REDIS_URL
    CELERY_RESULT_BACKEND: str = REDIS_URL

    CLINICAL_BERT_MODEL: str = "emilyalsentzer/Bio_ClinicalBERT"
    MEDSPACY_MODEL_NAME: str = "en_core_sci_sm"
    UMLS_API_KEY: Optional[str] = os.getenv("UMLS_API_KEY", None)

    OCR_ENGINE: str = "tesseract"
    TESSERACT_PATH: str = r"C:\Program Files\Tesseract-OCR\tesseract.exe"

    FAISS_INDEX_PATH: str = "data/indices/icd10_cpt_index.faiss"

    # API Configuration
    API_V1_STR: str = "/api/v1"
    PROJECT_NAME: str = "AutoAuth Clinical Justification Agent"

    class Config:
        env_file = ".env"

settings = Settings()
