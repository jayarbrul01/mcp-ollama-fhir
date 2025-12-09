import os

class Config:
  FHIR_BASE_URL = os.getenv("FHIR_BASE_URL", "https://hapi.fhir.org/baseR4")
  FHIR_AUTH_TOKEN = os.getenv("FHIR_AUTH_TOKEN", "")
  ATTACHMENTS_DB_PATH = os.getenv("ATTACHMENTS_DB_PATH", "./data/attachments.db")
  ATTACHMENTS_DIR = os.getenv("ATTACHMENTS_DIR", "./data/files")
  OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
