import os
import threading
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.routes.chat import router as chat_router
from app.routes.health import router as health_router
from app.routes.news import router as news_router
from app.routes.risk import router as risk_router


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Warm the classification cache in the background so the first page load is fast.
    from app.services.risk_engine import get_enriched_news
    threading.Thread(target=get_enriched_news, daemon=True).start()
    yield


app = FastAPI(title="SupplyGuard API", lifespan=lifespan)

# The Vite dev server proxies /api, so CORS only matters for direct access / deployments.
origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000,http://localhost:5173,http://127.0.0.1:5173"
).split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)

for r in (news_router, risk_router, chat_router, health_router):
    app.include_router(r, prefix="/api")


@app.get("/")
def root():
    return {"message": "SupplyGuard API is running", "docs": "/docs"}
