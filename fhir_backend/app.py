import logging
import os
from flask import Flask, jsonify, request, send_file
from flask_cors import CORS

from config import Config
from models import init_db, search_attachments as search_attachments_db
from fhir_client import FhirClient
from attachments import sync_patient_attachments
from agent import ollama_chat
from mcp_server import call_tool

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def create_app() -> Flask:
  app = Flask(__name__)
  CORS(app)
  app.config.from_object(Config)

  init_db()
  fhir = FhirClient()

  @app.route("/health", methods=["GET"])
  def health():
    return jsonify({"status": "ok"}), 200

  @app.route("/api/patients/<patient_id>/summary", methods=["GET"])
  def patient_summary(patient_id):
    patient = fhir.get_patient(patient_id)
    conditions = fhir.get_conditions(patient_id)
    meds = fhir.get_medications(patient_id)
    labs = fhir.get_labs(patient_id)
    reports = fhir.get_diagnostic_reports(patient_id)
    imaging = fhir.get_imaging_studies(patient_id)
    return jsonify({
      "patient": patient,
      "conditions": conditions,
      "medications": meds,
      "labs": labs,
      "diagnostic_reports": reports,
      "imaging_studies": imaging,
    })

  @app.route("/api/patients/<patient_id>/attachments/sync", methods=["POST"])
  def sync_attachments_route(patient_id):
    attachments = sync_patient_attachments(patient_id, fhir)
    return jsonify({"attachments": attachments})

  @app.route("/api/patients/<patient_id>/attachments", methods=["GET"])
  def list_attachments(patient_id):
    # For demo: search DB without query to list all
    results = search_attachments_db("*", patient_id)
    return jsonify({"attachments": results})

  @app.route("/api/attachments/search", methods=["GET"])
  def search_attachments():
    query = request.args.get("q", "")
    patient_id = request.args.get("patientId")
    results = search_attachments_db(query, patient_id)
    return jsonify({"results": results})

  @app.route("/api/attachments/<attachment_id>/download", methods=["GET"])
  def download_attachment(attachment_id):
    # Minimal: read from DB to get path
    from models import get_conn
    conn = get_conn()
    cur = conn.cursor()
    cur.execute("SELECT * FROM attachments WHERE id = ?", (attachment_id,))
    row = cur.fetchone()
    conn.close()
    if not row:
      return jsonify({"error": "Not found"}), 404
    path = row["file_path"]
    if not os.path.exists(path):
      return jsonify({"error": "File missing"}), 404
    return send_file(path, as_attachment=True)

  @app.route("/api/chat", methods=["POST"])
  def chat():
    data = request.get_json(force=True)
    user_message = data.get("message", "")
    patient_id = data.get("patientId")
    
    print("Chat message for patient:", patient_id)
    print("User message:", user_message)

    # Optional simple grounding: include summary snippet
    context = ""
    if patient_id:
      print("Getting context for patient:", patient_id)
      try:
        summary = fhir.get_conditions(patient_id)
        print("Patient conditions summary:", summary)
        context = f"Patient {patient_id} has conditions: " + ", ".join(
          c.get("code", {}).get("text", "Unknown") for c in summary[:5]
        )
      except Exception as e:
        logger.exception("Error getting context: %s", e)

    messages = [
      {
        "role": "system",
        "content": (
          "You are a clinical assistant. Use the provided context to answer. "
          "If you are unsure, say so. Do not invent new diagnoses."
        ),
      },
      {
        "role": "user",
        "content": f"Context: {context}\n\nQuestion: {user_message}",
      },
    ]
    
    reply = ollama_chat(messages)
    return jsonify({"reply": reply})

  @app.route("/mcp", methods=["POST"])
  def mcp_endpoint():
    """
    Minimal JSON-RPC style MCP endpoint:
    { "jsonrpc": "2.0", "id": "1", "method": "call_tool",
      "params": {"name": "get_patient_summary", "arguments": {...}} }
    """
    payload = request.get_json(force=True)
    method = payload.get("method")
    if method != "call_tool":
      return jsonify({"error": "Unsupported method"}), 400
    params = payload.get("params", {})
    name = params.get("name")
    args = params.get("arguments", {})
    try:
      result = call_tool(name, args)
      return jsonify({"jsonrpc": "2.0", "id": payload.get("id"), "result": result})
    except Exception as e:
      logger.exception("MCP error")
      return jsonify({
        "jsonrpc": "2.0",
        "id": payload.get("id"),
        "error": {"message": str(e)},
      }), 500

  return app

app = create_app()

if __name__ == "__main__":
  app = create_app()
  app.run(host="0.0.0.0", port=8000)
