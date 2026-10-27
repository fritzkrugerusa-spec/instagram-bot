from __future__ import annotations

import logging
import os
from wsgiref.simple_server import make_server

from sanacore_bot.web import create_application


logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"), format="%(message)s")
application = create_application()


if __name__ == "__main__":
    port = int(os.getenv("PORT", "10000"))
    with make_server("0.0.0.0", port, application) as server:
        logging.getLogger(__name__).info("listening_on=%s", port)
        server.serve_forever()
