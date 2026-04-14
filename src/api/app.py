"""
FastAPI application initialization and startup
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import logging

from src.config import settings
from src.logger import setup_logging
from src.api.routes import router

# Setup logging
logger = setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    logger.info("=== RTA Email Triage System Starting ===")
    logger.info(f"Configuration: {settings.LOG_LEVEL}")
    yield
    logger.info("=== RTA Email Triage System Shutting Down ===")


# Create FastAPI app
app = FastAPI(
    title="RTA Email Triage System",
    description="AI-powered email classification, compliance validation, and response system",
    version="1.0.0",
    lifespan=lifespan
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routes
app.include_router(router)


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "name": "RTA Email Triage System",
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "openapi": "/openapi.json"
    }
