"""aiohttp Application factory: REST API, SSE daemon proxy, and Vue SPA hosting."""

from __future__ import annotations

import logging
from pathlib import Path
from urllib.parse import urlparse

from aiohttp import web

from gui.core.paths import ROOT
from gui.web.routes import (
    anima,
    curation,
    daemon,
    moss,
    preprocess,
    qwen,
    services,
    system,
    toolkits,
)

logger = logging.getLogger(__name__)

WEB_DIST_DIR = ROOT / "web" / "dist"


@web.middleware
async def api_error_and_cors_middleware(
    request: web.Request, handler
) -> web.StreamResponse:
    """Attach dev-friendly CORS headers and uniform JSON error responses for /api."""
    if request.method == "OPTIONS":
        resp = web.Response(status=204)
    else:
        try:
            resp = await handler(request)
        except web.HTTPException:
            raise
        except Exception as exc:
            if request.path.startswith("/api/"):
                logger.exception("Unhandled API error on %s", request.path)
                resp = web.json_response(
                    {"ok": False, "error": str(exc), "type": type(exc).__name__},
                    status=500,
                )
            else:
                raise

    origin = request.headers.get("Origin")
    if origin:
        parsed = urlparse(origin)
        if parsed.scheme == "http" and parsed.hostname in ("localhost", "127.0.0.1"):
            resp.headers["Access-Control-Allow-Origin"] = origin
            resp.headers["Access-Control-Allow-Methods"] = (
                "GET, POST, PUT, PATCH, DELETE, OPTIONS"
            )
            resp.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
    return resp


def _spa_index_handler(dist_dir: Path):
    index_file = dist_dir / "index.html"

    async def handle(request: web.Request) -> web.StreamResponse:
        rel = request.match_info.get("tail", "").lstrip("/")
        if rel:
            candidate = (dist_dir / rel).resolve()
            try:
                candidate.relative_to(dist_dir.resolve())
                if candidate.is_file():
                    headers = None
                    if rel.startswith("assets/"):
                        headers = {"Cache-Control": "public, max-age=31536000, immutable"}
                    elif rel.startswith("mascots/"):
                        headers = {"Cache-Control": "public, max-age=86400"}
                    return web.FileResponse(candidate, headers=headers)
            except ValueError:
                pass
        if index_file.is_file():
            return web.FileResponse(index_file, headers={"Cache-Control": "no-cache"})
        return web.Response(
            text=(
                "<!doctype html><html><body style='font-family:sans-serif;padding:32px'>"
                "<h1>KoHaKuFurnace</h1>"
                "<p>Frontend build not found at <code>web/dist/index.html</code>. "
                "Run <code>cd web && pnpm build</code> or use Vite dev server.</p>"
                "</body></html>"
            ),
            content_type="text/html",
            status=503,
        )

    return handle


TB_MANAGER_KEY = web.AppKey("tb_manager", services.TensorBoardManager)


def create_app(
    *, dist_dir: Path | None = None, host: str = "127.0.0.1"
) -> web.Application:
    app = web.Application(
        middlewares=[api_error_and_cors_middleware],
        client_max_size=32 * 1024 * 1024,
    )
    app[TB_MANAGER_KEY] = services.TensorBoardManager(host=host)

    system.register(app)
    anima.register(app)
    curation.register(app)
    preprocess.register(app)
    toolkits.register(app)
    moss.register(app)
    qwen.register(app)
    daemon.register(app)
    services.register(app)

    static_root = dist_dir or WEB_DIST_DIR
    spa_handler = _spa_index_handler(static_root)
    app.router.add_get("/", spa_handler)
    app.router.add_get("/{tail:.*}", spa_handler)

    async def _cleanup(app_inst: web.Application) -> None:
        tb = app_inst.get(TB_MANAGER_KEY)
        if tb is not None:
            tb.stop()

    app.on_cleanup.append(_cleanup)
    return app
