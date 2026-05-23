"""Sample FastAPI application entrypoint."""

from fastapi import FastAPI

from app.routes import users, auth

app = FastAPI(title="Sample Basic API")

app.include_router(users.router)
app.include_router(auth.router)


@app.get("/health")
async def health_check():
    """Simple health check endpoint."""
    return {"status": "ok"}