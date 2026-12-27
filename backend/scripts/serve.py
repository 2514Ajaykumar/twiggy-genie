"""Single worker with a shared admission budget and in-process MCP lifespan."""
import logging
import os
import sys
from pathlib import Path

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def main():
    port = int(os.getenv("PORT", "10000"))
    os.environ["APP_ENV"] = "production"
    os.environ.setdefault("MCP_BASE_URL", f"http://127.0.0.1:{port}")
    if os.environ["MCP_BASE_URL"].rstrip("/") != f"http://127.0.0.1:{port}":
        raise RuntimeError("MCP_BASE_URL must match loopback and PORT")
    logging.disable(logging.INFO)
    uvicorn.run(
        "app.main:app", host="0.0.0.0", port=port, workers=1, lifespan="on",
        access_log=False, log_level="warning", proxy_headers=False,
        timeout_graceful_shutdown=25, timeout_keep_alive=5,
    )


if __name__ == "__main__":
    main()
