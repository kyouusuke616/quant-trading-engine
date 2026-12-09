from _common import Base, api


class handler(Base):
    def do_GET(self):
        self.reply(*api.safe(api.fixtures))
