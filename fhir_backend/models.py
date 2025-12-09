import os
import sqlite3
from typing import List, Dict

from config import Config

DB_PATH = Config.ATTACHMENTS_DB_PATH

# Ensure directory
os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)

def get_conn():
  conn = sqlite3.connect(DB_PATH)
  conn.row_factory = sqlite3.Row
  return conn

def init_db():
  conn = get_conn()
  cur = conn.cursor()
  # Main table
  cur.execute("""
    CREATE TABLE IF NOT EXISTS attachments (
      id TEXT PRIMARY KEY,
      patient_id TEXT,
      resource_type TEXT,
      resource_id TEXT,
      title TEXT,
      content_type TEXT,
      file_path TEXT,
      created_at TEXT
    );
  """)
  # FTS5 virtual table for text content
  cur.execute("""
    CREATE VIRTUAL TABLE IF NOT EXISTS attachments_fts
    USING fts5(
      attachment_id,
      patient_id,
      resource_ref,
      title,
      content
    );
  """)
  conn.commit()
  conn.close()

def index_attachment(doc: Dict):
  """
  doc: {
    id, patient_id, resource_type, resource_id,
    title, content_type, file_path, created_at, content_text
  }
  """
  conn = get_conn()
  cur = conn.cursor()
  cur.execute("""
    INSERT OR REPLACE INTO attachments
    (id, patient_id, resource_type, resource_id, title, content_type, file_path, created_at)
    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
  """, (
    doc["id"], doc["patient_id"], doc["resource_type"], doc["resource_id"],
    doc["title"], doc["content_type"], doc["file_path"], doc["created_at"]
  ))
  cur.execute("""
    INSERT INTO attachments_fts (attachment_id, patient_id, resource_ref, title, content)
    VALUES (?, ?, ?, ?, ?)
  """, (
    doc["id"], doc["patient_id"],
    f'{doc["resource_type"]}/{doc["resource_id"]}',
    doc["title"],
    doc["content_text"],
  ))
  conn.commit()
  conn.close()

def search_attachments(query: str, patient_id: str = None) -> List[Dict]:
  conn = get_conn()
  cur = conn.cursor()
  if patient_id:
    cur.execute("""
      SELECT a.*, snippets.attach_snippet as snippet
      FROM attachments a
      JOIN (
        SELECT attachment_id,
          snippet(attachments_fts, 4, '<mark>', '</mark>', '…', 10) AS attach_snippet
        FROM attachments_fts
        WHERE attachments_fts MATCH ?
          AND patient_id = ?
      ) snippets
      ON a.id = snippets.attachment_id
      ORDER BY a.created_at DESC
    """, (query, patient_id))
  else:
    cur.execute("""
      SELECT a.*, snippets.attach_snippet as snippet
      FROM attachments a
      JOIN (
        SELECT attachment_id,
          snippet(attachments_fts, 4, '<mark>', '</mark>', '…', 10) AS attach_snippet
        FROM attachments_fts
        WHERE attachments_fts MATCH ?
      ) snippets
      ON a.id = snippets.attachment_id
      ORDER BY a.created_at DESC
    """, (query,))
  rows = [dict(r) for r in cur.fetchall()]
  conn.close()
  return rows
