import requests
from typing import List, Dict
from config import Config

def ollama_chat(messages: List[Dict], model: str = "llama3") -> str:
  url = f"{Config.OLLAMA_BASE_URL}/api/chat"
  payload = {"model": model, "messages": messages, "stream": False}
  resp = requests.post(url, json=payload, timeout=120)
  resp.raise_for_status()
  data = resp.json()
  
  print("Ollama response data:", data)
  
  # Ollama streaming vs non-streaming; for simplicity assume single message
  return data["message"]["content"]
