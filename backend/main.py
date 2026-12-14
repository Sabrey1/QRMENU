from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.cors import CORSMiddleware
from app.dependencies import Db, require_auth_for_writes
from app.config import settings
from app.api.v1.router import router as v1_router
from app.api.v1.routers import public
from app.services import public as public_service
from app.rate_limit import RateLimitMiddleware
from app.security import SecurityHeadersMiddleware

def create_app() -> FastAPI:
    app = FastAPI(
        title="QR Menu API",
        dependencies=[Depends(require_auth_for_writes)],
        # docs_url="/docs" if settings.enable_docs else None,
        redoc_url="/redoc" if settings.enable_docs else None,
        openapi_url="/openapi.json" if settings.enable_docs else None,
    )
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["https://emenu.sabrey.xyz", "http://localhost:5173"],
        allow_origin_regex=r"https://[a-z0-9-]+\.sabrey\.xyz",
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Accept"],
    )
    app.add_middleware(SecurityHeadersMiddleware)
    app.include_router(v1_router, prefix="/v1")
    # Keep existing clients working while they migrate to the versioned URLs.
    app.include_router(v1_router, include_in_schema=False)
    serve_frontend = settings.serve_frontend
    frontend_dist = settings.frontend_dist_dir
    if serve_frontend:
        if not (frontend_dist / "index.html").is_file() or not (frontend_dist / "assets").is_dir():
            raise RuntimeError("Frontend build missing; build frontend before enabling SERVE_FRONTEND")
        app.mount("/assets", StaticFiles(directory=frontend_dist / "assets"), name="frontend-assets")
        if (frontend_dist / "fonts").is_dir():
            app.mount("/fonts", StaticFiles(directory=frontend_dist / "fonts"), name="frontend-fonts")

    @app.get("/healthz", include_in_schema=False)
    def health():
        return {"status": "ok"}

    @app.get("/")
    def home(request: Request, db: Db):
        if serve_frontend:
            return FileResponse(frontend_dist / "index.html")
        slug = public.slug_from_request(request)
        if slug:
            return public_service.get_menu(db, slug)
        return {"message": "QR Menu API is running"}

    if serve_frontend:
        @app.get("/register", include_in_schema=False)
        @app.get("/login", include_in_schema=False)
        @app.get("/admin", include_in_schema=False)
        @app.get("/admin/{path:path}", include_in_schema=False)
        def frontend_route():
            return FileResponse(frontend_dist / "index.html")

    return app


app = create_app()
