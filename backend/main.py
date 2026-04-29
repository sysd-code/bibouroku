from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from routers.todos import router as todos_router
from routers.report import router as report_router
import storage


@asynccontextmanager
async def lifespan(app: FastAPI):
    storage.rebuild_index()
    yield


app = FastAPI(title="Bibouroku Todo API", lifespan=lifespan)
app.include_router(todos_router)
app.include_router(report_router)

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def serve_index():
    return FileResponse(FRONTEND_DIR / "index.html")
