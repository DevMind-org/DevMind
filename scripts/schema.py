"""Export the same OpenAPI contract used by the live server, without a running database."""
import json
from pathlib import Path

from backend.app.main import app

if __name__ == "__main__":
    dest = Path(".devmind/openapi.json")
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(app.openapi()), encoding="utf8")
