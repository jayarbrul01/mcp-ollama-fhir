import logging
import time
from typing import Dict, List, Optional

import requests
from config import Config

logger = logging.getLogger(__name__)

class FhirClient:
  def __init__(self, base_url: str = None, auth_token: str = None):
    self.base_url = base_url or Config.FHIR_BASE_URL.rstrip("/")
    self.auth_token = auth_token or Config.FHIR_AUTH_TOKEN

  def _headers(self) -> Dict[str, str]:
    headers = {"Accept": "application/fhir+json"}
    if self.auth_token:
      headers["Authorization"] = f"Bearer {self.auth_token}"
    return headers

  def _log_call(self, method: str, url: str, status: int, elapsed: float, patient_id: Optional[str] = None):
    logger.info(
      "FHIR_CALL",
      extra={
        "method": method,
        "url": url,
        "status": status,
        "elapsed_ms": int(elapsed * 1000),
        "patient_id": patient_id,
      },
    )

  def _get(self, path: str, params: Dict = None, patient_id: Optional[str] = None) -> Dict:
    url = f"{self.base_url}/{path.lstrip('/')}"
    t0 = time.time()
    resp = requests.get(url, headers=self._headers(), params=params or {})
    elapsed = time.time() - t0
    self._log_call("GET", resp.url, resp.status_code, elapsed, patient_id)
    resp.raise_for_status()
    return resp.json()

  def _get_all_pages(self, path: str, params: Dict = None, patient_id: Optional[str] = None) -> List[Dict]:
    bundle = self._get(path, params, patient_id)
    entries = bundle.get("entry", [])[:]
    # Follow paging links if present
    while True:
      next_link = next(
        (l["url"] for l in bundle.get("link", []) if l.get("relation") == "next"),
        None,
      )
      if not next_link:
        break
      t0 = time.time()
      resp = requests.get(next_link, headers=self._headers())
      elapsed = time.time() - t0
      self._log_call("GET", next_link, resp.status_code, elapsed, patient_id)
      resp.raise_for_status()
      bundle = resp.json()
      entries.extend(bundle.get("entry", []))
    return entries

  def get_patient(self, patient_id: str) -> Dict:
    print("Getting patient:", patient_id)
    return self._get(f"Patient/{patient_id}", patient_id=patient_id)

  def get_conditions(self, patient_id: str) -> List[Dict]:
    print("Getting conditions for patient:", patient_id)
    entries = self._get_all_pages("Condition", {"patient": patient_id}, patient_id)
    return [e["resource"] for e in entries]

  def get_medications(self, patient_id: str) -> List[Dict]:
    entries = self._get_all_pages("MedicationRequest", {"patient": patient_id}, patient_id)
    return [e["resource"] for e in entries]

  def get_labs(self, patient_id: str) -> List[Dict]:
    params = {"patient": patient_id, "category": "laboratory"}
    entries = self._get_all_pages("Observation", params, patient_id)
    return [e["resource"] for e in entries]

  def get_diagnostic_reports(self, patient_id: str) -> List[Dict]:
    entries = self._get_all_pages("DiagnosticReport", {"patient": patient_id}, patient_id)
    return [e["resource"] for e in entries]

  def get_imaging_studies(self, patient_id: str) -> List[Dict]:
    entries = self._get_all_pages("ImagingStudy", {"patient": patient_id}, patient_id)
    return [e["resource"] for e in entries]

  def get_document_references(self, patient_id: str) -> List[Dict]:
    entries = self._get_all_pages("DocumentReference", {"patient": patient_id}, patient_id)
    return [e["resource"] for e in entries]

  def get_binary(self, binary_id: str) -> bytes:
    url = f"{self.base_url}/Binary/{binary_id}"
    t0 = time.time()
    resp = requests.get(url, headers=self._headers())
    elapsed = time.time() - t0
    self._log_call("GET", url, resp.status_code, elapsed, None)
    resp.raise_for_status()
    return resp.content
