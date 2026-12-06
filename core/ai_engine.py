import requests
from config import OLLAMA_BASE_URL, REQUEST_TIMEOUT_SECONDS

def list_local_models():
    try:
        response = requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=5)
        response.raise_for_status()
        return [item["name"] for item in response.json().get("models", [])]
    except requests.RequestException:
        return []

def chat_with_ollama(model, messages, system_prompt):
    payload_messages = [{"role": "system", "content": system_prompt}]
    payload_messages.extend(messages)
    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json={"model": model, "messages": payload_messages, "stream": False},
        timeout=REQUEST_TIMEOUT_SECONDS
    )
    response.raise_for_status()
    data = response.json()
    return data.get("message", {}).get("content", "The model returned an empty response.")
