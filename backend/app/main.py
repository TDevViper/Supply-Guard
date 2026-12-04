from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.alerts import router as alerts_router
from app.routes.chat import router as chat_router
from app.routes.feedback import router as feedback_router
from app.routes.health import router as health_router
from app.routes.news import router as news_router
from app.routes.risk import router as risk_router
from app.routes.stream import router as stream_router
from app.routes.supply_chain import router as supply_chain_router
from app.routes.trend import router as trend_router
from app.services.ingestion_service import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(_: FastAPI):
    start_scheduler()
    try:
        yield
    finally:
        stop_scheduler()


app = FastAPI(title="SupplyGuard API", lifespan=lifespan)

# The Vite dev server proxies /api, so CORS only matters for direct access / deployments.
origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["*"],
)

for r in (
    news_router, risk_router, chat_router, health_router,
    trend_router, feedback_router, supply_chain_router, alerts_router, stream_router,
):
    app.include_router(r, prefix="/api")


@app.get("/")
def root():
    return {"message": "SupplyGuard API is running", "docs": "/docs"}
