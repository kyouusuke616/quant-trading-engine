import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from qtre.panel import api  # noqa: E402
from qtre.panel.http import Base  # noqa: E402

import json  # noqa: E402


class handler(Base):
    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(min(size, 4096)) or b"{}")
        except ValueError:
            payload = None
        self.reply(*api.safe(api.simulate, payload))
