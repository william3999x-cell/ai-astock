"""AI Astock Backend - FastAPI Application"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dashboard import router as dashboard_router
from app.api.providers import router as providers_router
from app.api.market_scan import router as scan_router
from app.api.watchlist import router as watchlist_router
from app.api.strategies import router as strategies_router
from app.api.paper_trading import router as paper_router
from app.api.reports import router as reports_router
from app.api.stocks import router as stocks_router
from app.api.ai_decisions import router as ai_router
from app.api.minute_replay import router as replay_router

app = FastAPI(
    title="A股AI策略投研工作台",
    version="0.1.0",
    docs_url="/api/docs",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(dashboard_router)
app.include_router(providers_router)
app.include_router(scan_router)
app.include_router(watchlist_router)
app.include_router(strategies_router)
app.include_router(paper_router)
app.include_router(reports_router)
app.include_router(stocks_router)
app.include_router(ai_router)
app.include_router(replay_router)


@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": "0.1.0"}
