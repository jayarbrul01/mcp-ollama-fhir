import os
import uuid
import datetime
from typing import Dict, List

from config import Config
from models import index_attachment
from fhir_client import FhirClient
from PyPDF2 import PdfReader

ATTACH_DIR = Config.ATTACHMENTS_DIR
os.makedirs(ATTACH_DIR, exist_ok=True)

def _extract_text_from_pdf(path: str) -> str:
  try:
    reader = PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)
  except Exception:
    return ""

def _extract_text_from_plain(path: str) -> str:
  try:
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
      return f.read()
  except Exception:
    return ""

def extract_text(path: str, content_type: str) -> str:
  if content_type == "application/pdf":
    return _extract_text_from_pdf(path)
  if content_type.startswith("text/"):
    return _extract_text_from_plain(path)
  # For brevity, DOCX, etc. can be added
  return ""

def sync_patient_attachments(patient_id: str, fhir: FhirClient) -> List[Dict]:
  """Fetch DocumentReference and related Binary, store locally, index in FTS."""
  doc_refs = fhir.get_document_references(patient_id)
  attachments_meta: List[Dict] = []

  for dr in doc_refs:
    dr_id = dr.get("id")
    title = dr.get("description") or dr.get("title") or "Document"
    content_list = dr.get("content", [])
    for c in content_list:
      attachment = c.get("attachment", {})
      content_type = attachment.get("contentType", "application/octet-stream")
      url = attachment.get("url", "")
      if not url:
        continue

      # Typical: url is "Binary/{id}" or absolute
      if url.startswith("Binary/"):
        binary_id = url.split("/", 1)[1]
        data = fhir.get_binary(binary_id)
      elif url.startswith("http"):
        # Fallback: external URL
        import requests
        resp = requests.get(url)
        resp.raise_for_status()
        data = resp.content
      else:
        # Unsupported URL form
        continue

      attach_id = str(uuid.uuid4())
      ext = "bin"
      if content_type == "application/pdf":
        ext = "pdf"
      elif content_type.startswith("text/"):
        ext = "txt"

      filename = f"{attach_id}.{ext}"
      file_path = os.path.join(ATTACH_DIR, filename)
      with open(file_path, "wb") as f:
        f.write(data)

      text_content = extract_text(file_path, content_type)
      doc = {
        "id": attach_id,
        "patient_id": patient_id,
        "resource_type": "DocumentReference",
        "resource_id": dr_id,
        "title": title,
        "content_type": content_type,
        "file_path": file_path,
        "created_at": datetime.datetime.utcnow().isoformat() + "Z",
        "content_text": text_content,
      }
      index_attachment(doc)
      attachments_meta.append(doc)

  return attachments_meta
