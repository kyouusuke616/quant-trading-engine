from _common import Base, api, parse_qs, urlparse


class handler(Base):
    def do_GET(self):
        symbol = parse_qs(urlparse(self.path).query).get("symbol", [""])[0]
        self.reply(*api.safe(api.ticker, symbol))
