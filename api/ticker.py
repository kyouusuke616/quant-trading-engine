import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from qtre.panel import api  # noqa: E402
from qtre.panel.http import Base  # noqa: E402

from urllib.parse import parse_qs, urlparse  # noqa: E402


class handler(Base):
    def do_GET(self):
        symbol = parse_qs(urlparse(self.path).query).get("symbol", [""])[0]
        self.reply(*api.safe(api.ticker, symbol))
