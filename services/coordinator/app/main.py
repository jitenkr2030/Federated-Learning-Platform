"""
Federated Learning Coordinator - Main Application
Production-grade orchestrator for federated learning rounds
"""
from fastapi import FastAPI, HTTPException, Depends, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from contextlib import asynccontextmanager
import logging
import sys

from .api import rounds, clients, models, admin, health
from .core.config import settings
from .core.security import verify_token
from .db.database import init_db, close_db
from .utils.logging_config import setup_logging

# Setup logging
setup_logging()
logger = logging.getLogger("coordinator")

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager"""
    logger.info("Starting FL Coordinator...")
    await init_db()
    yield
    logger.info("Shutting down FL Coordinator...")
    await close_db()

app = FastAPI(
    title="Federated Learning Coordinator",
    description="Production-grade orchestrator for federated learning platforms",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc"
)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health.router, tags=["Health"])
app.include_router(rounds.router, prefix="/api/v1/rounds", tags=["Rounds"])
app.include_router(clients.router, prefix="/api/v1/clients", tags=["Clients"])
app.include_router(models.router, prefix="/api/v1/models", tags=["Models"])
app.include_router(admin.router, prefix="/api/v1/admin", tags=["Admin"])

@app.get("/")
async def root():
    return {
        "service": "Federated Learning Coordinator",
        "version": "1.0.0",
        "status": "operational"
    }
