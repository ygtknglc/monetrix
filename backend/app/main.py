from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.routers import (
    accounts, anomalies, ask, audit, auth, categories, dashboard, documents, forecast, invoices, members, transactions, uploads,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    get_settings()  # fail fast on missing or weak configuration
    yield


app = FastAPI(title="MONETRIX", description="Monetary intelligence, reimagined.", lifespan=lifespan)
for module in (auth, accounts, members, uploads, categories, transactions, dashboard, audit, ask, forecast, anomalies,
               documents, invoices):
    app.include_router(module.router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
