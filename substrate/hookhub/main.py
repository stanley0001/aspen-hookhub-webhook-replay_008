from fastapi import FastAPI

from hookhub.routes import events as event_routes
from hookhub.routes import webhooks as webhook_routes


app = FastAPI(title="hookhub")
app.include_router(webhook_routes.router)
app.include_router(event_routes.router)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
