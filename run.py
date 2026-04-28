import tomllib
from pathlib import Path
import uvicorn

CONFIG_FILE = Path(__file__).parent / "config.toml"


def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "rb") as f:
            return tomllib.load(f)
    return {}


if __name__ == "__main__":
    config = load_config()
    server = config.get("server", {})
    host = server.get("host", "127.0.0.1")
    port = server.get("port", 8030)

    uvicorn.run("backend.main:app", host=host, port=port, reload=True)
