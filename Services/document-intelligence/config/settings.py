# settings.py
import os
from dotenv import load_dotenv

load_dotenv()

# --- Storage paths ---
RAW_DOCS_DIR = os.getenv("RAW_DOCS_DIR", "./data/raw")
PARSED_OUTPUT_DIR = os.getenv("PARSED_OUTPUT_DIR", "./data/parsed")

# --- Vector store ---
VECTOR_STORE_URL = os.getenv("VECTOR_STORE_URL", "http://localhost:8001")
VECTOR_COLLECTION_NAME = os.getenv("VECTOR_COLLECTION_NAME", "iris_docs")

# --- Embeddings (Mohiddin's service) ---
EMBEDDINGS_SERVICE_URL = os.getenv("EMBEDDINGS_SERVICE_URL", "http://localhost:8002/embed")

# --- OCR / scanned doc parsing ---
OCR_ENGINE = os.getenv("OCR_ENGINE", "tesseract")
OCR_MIN_CONFIDENCE = float(os.getenv("OCR_MIN_CONFIDENCE", "0.6"))

# --- Dev/mock toggles ---
USE_MOCK_KG = os.getenv("USE_MOCK_KG", "true").lower() == "true"
USE_MOCK_EMBEDDINGS = os.getenv("USE_MOCK_EMBEDDINGS", "true").lower() == "true"