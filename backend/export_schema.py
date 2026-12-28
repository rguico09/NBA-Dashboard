"""Write web/openapi.json, which the front-end's types are generated from. Run with: npm run types"""

import json
from pathlib import Path

from backend.main import app

PATH = Path(__file__).resolve().parent.parent / "web" / "openapi.json"


def schema():
    return json.dumps(app.openapi(), indent=2, ensure_ascii=False) + "\n"


if __name__ == "__main__":
    PATH.write_text(schema())
