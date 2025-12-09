from typing import Any, Dict
from fhir_client import FhirClient
from models import search_attachments as search_attachments_db

fhir = FhirClient()

def call_tool(name: str, params: Dict[str, Any]) -> Any:
  if name == "get_patient_summary":
    pid = params["patient_id"]
    patient = fhir.get_patient(pid)
    conditions = fhir.get_conditions(pid)
    meds = fhir.get_medications(pid)
    labs = fhir.get_labs(pid)
    reports = fhir.get_diagnostic_reports(pid)
    imaging = fhir.get_imaging_studies(pid)
    return {
      "patient": patient,
      "conditions": conditions,
      "medications": meds,
      "labs": labs,
      "diagnostic_reports": reports,
      "imaging_studies": imaging,
    }
  if name == "search_attachments":
    query = params["query"]
    patient_id = params.get("patient_id")
    return {"results": search_attachments_db(query, patient_id)}
  raise ValueError(f"Unknown MCP tool: {name}")
