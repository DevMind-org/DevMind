import time
import requests

from models.serving.model_config import OLLAMA_BASE_URL, DEFAULT_MODEL


def generate(prompt: str, model: str = DEFAULT_MODEL) -> str:
    start = time.time()

    response = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json={
            "model": model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "stream": False,
            "think": False,
            "options": {
                "num_predict": 250, # can be updated later just for testing
                "temperature": 0
            }
        }
    )

    response.raise_for_status()

    data = response.json()

    elapsed = time.time() - start

    print(f"\nInference time: {elapsed:.2f}s")
    print(f"Tokens generated: {data.get('eval_count')}")
    print(f"Tokens/s: {data.get('eval_count', 0) / (data.get('eval_duration', 1) / 1e9):.2f}")

    return data["message"]["content"]