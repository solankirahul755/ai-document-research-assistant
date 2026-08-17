from fastapi import FastAPI
from app.api.upload import router as upload_router
from app.api.search import router as search_router

app = FastAPI(
    title="AI Document Research Assistant",
    description="AI-powered document research and question answering system",
    version="1.0.0"
)


@app.get("/")
def home():
    return {
        "message": "AI Document Research Assistant API is running"
    }


app.include_router(upload_router, prefix="/api")
app.include_router(search_router, prefix="/api")