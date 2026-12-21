from fastapi import FastAPI

from api.stream_endpoints import router as stream_router
from api.telemetry_endpoints import router as telemetry_router

app = FastAPI(title="AnnabanOS API")
app.include_router(stream_router)
app.include_router(telemetry_router)
