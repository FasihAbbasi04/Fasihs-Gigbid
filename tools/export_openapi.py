"""Write FastAPI's OpenAPI schema to a file (input for the generated TypeScript client)."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from apps.api.main import api

out = Path(sys.argv[1] if len(sys.argv) > 1 else "openapi.json")
out.write_text(json.dumps(api.openapi(), indent=2), encoding="utf-8")
print(f"wrote {out}")
