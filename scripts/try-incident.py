import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from handlers.incident_handler import handler  # noqa: E402

event = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
print(handler(event, None))