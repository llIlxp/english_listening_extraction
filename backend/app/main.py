"""HTTP entry point; recognition and parsing will live in separate modules."""

from fastapi import FastAPI

app = FastAPI(title="English Listening", version="0.1.0")


@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
