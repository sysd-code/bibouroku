import sys
import shutil
import tomllib
import uvicorn
from pathlib import Path

CONFIG_FILE = Path(__file__).parent / "config.toml"
BACKEND_DIR = Path(__file__).parent / "backend"


def clear_pycache():
    for cache_dir in BACKEND_DIR.rglob("__pycache__"):
        shutil.rmtree(cache_dir, ignore_errors=True)


def load_config():
    if CONFIG_FILE.exists():
        with open(CONFIG_FILE, "rb") as f:
            return tomllib.load(f)
    return {}


if __name__ == "__main__":
    clear_pycache()

    # backend/ をsys.pathの先頭に追加してからアプリをインポート
    backend_str = str(BACKEND_DIR.resolve())
    if backend_str in sys.path:
        sys.path.remove(backend_str)
    sys.path.insert(0, backend_str)

    import main as app_module

    config = load_config()
    server = config.get("server", {})
    host = server.get("host", "127.0.0.1")
    port = server.get("port", 8030)

    uvicorn.run(app_module.app, host=host, port=port)
