import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.router import api_router
from app.core.config import settings
from app.core.errors import register_exception_handlers

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="SaleSync: products, customers, sales orders, inventory and a manager approval workflow.",
)

# Paths that keep working after the deployment expires, so hosting health checks
# pass and the website can find out that it has expired.
ALWAYS_OPEN = {"/api/health", "/api/v1/status"}


# Registered before CORS so CORS stays the outer layer and the 410 response
# still carries CORS headers the browser can read.
@app.middleware("http")
async def expiry_guard(request: Request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in ALWAYS_OPEN and settings.is_expired():
        return JSONResponse(
            status_code=410,
            content={
                "code": "app_expired",
                "message": "This SaleSync deployment has expired.",
                "details": {"expired_at": settings.expires_at_utc.isoformat()},
            },
        )
    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix="/api/v1")


@app.get("/api/health", tags=["health"])
def health():
    return {"status": "ok"}
