from _common import Base, api, json


class handler(Base):
    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        try:
            payload = json.loads(self.rfile.read(min(size, 4096)) or b"{}")
        except ValueError:
            payload = None
        self.reply(*api.safe(api.simulate, payload))
