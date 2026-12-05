from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.routers import auth


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings()  # fail fast on missing or weak configuration
    yield


app = FastAPI(title="Finance Intelligence Platform", lifespan=lifespan)
app.include_router(auth.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
