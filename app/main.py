from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.upload import router as upload_router
from app.api.search import router as search_router
from app.api.documents import router as documents_router

from app.database import Base, engine
from app import models


# =========================
# CREATE DATABASE TABLES
# =========================

Base.metadata.create_all(bind=engine)


# =========================
# FASTAPI APP
# =========================

app = FastAPI(
    title="AI Document Research Assistant",
    description="AI-powered document research and question answering system",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# =========================
# HOME ROUTE
# =========================

@app.get("/")
def home():
    return {
        "message": "AI Document Research Assistant API is running"
    }


# =========================
# API ROUTES
# =========================

app.include_router(
    upload_router,
    prefix="/api"
)

app.include_router(
    search_router,
    prefix="/api"
)

app.include_router(
    documents_router,
    prefix="/api"
)