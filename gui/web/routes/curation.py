"""Native dataset curation and daemon-backed anime_tools stages."""

from __future__ import annotations

import asyncio
import sys
from functools import wraps
from pathlib import Path

import psutil
from aiohttp import web
from anime_tools._json import read_json
from anime_tools._walk import IMAGE_EXTENSIONS
from anime_tools.exclude import rel_key
from anime_tools.gui import dataset as ds
from anime_tools.gui import settings, stages
from PIL import Image

from gui.core import anime_tools_panel as atp
from gui.core.paths import ROOT
from gui.jobs import daemon as gui_daemon
from gui.web.routes.daemon import extract_job_id


def _within(path: Path, *bases: Path) -> Path:
    resolved = path.resolve()
    if not any(resolved.is_relative_to(base) for base in bases):
        raise ValueError("Path outside the allowed dataset roots")
    return resolved


def _settings() -> dict:
    # The standalone panel may have a different ANIME_TOOLS_HOME. Never
    # change process-wide environment variables in a request worker.
    path = atp.settings_path(ROOT)
    if path == settings.settings_path():
        return settings.load_settings()
    try:
        return read_json(path)
    except (OSError, ValueError):
        return {}


def _roots(saved: dict) -> ds.Roots:
    dataset = saved.get(ds.SETTINGS_KEY) or {}
    paths = {}
    for key, default in ds.DEFAULT_ROOTS.items():
        value = str(dataset.get(key) or "").strip() or default
        paths[key] = _within(ROOT / Path(value).expanduser(), ROOT)
    workspace = _within(ROOT / ds.WS.WORKSPACE, ROOT)
    _within(workspace / ds.WS.EXCLUDED_SUBDIR, workspace)
    return ds.Roots(**paths, workspace=workspace)


def _bindings(roots: ds.Roots, saved: dict) -> stages.Bindings:
    defaults = saved.get(stages.SETTINGS_KEY) or {}

    def beside(key, path):
        parent = path.parent if path.parent != ROOT else roots.workspace
        base = _within(ROOT / (defaults.get(key) or parent), ROOT)
        return base.relative_to(ROOT).as_posix()

    return stages.Bindings(
        roots={k: p.relative_to(ROOT).as_posix() for k, p in roots.items()},
        settings={k: str(defaults[k]).strip() for k in stages.SETTING_FIELDS.values() if defaults.get(k)},
        report_root=beside(stages.REPORT_SETTING, roots.dst),
        mask_root=beside(stages.MASK_SETTING, roots.masks),
    )


def _external_url() -> str | None:
    # find_running sends an HTTP request. Match the panel's launcher and its
    # listening socket locally so state refreshes stay offline.
    for proc in psutil.process_iter(["cmdline"]):
        args = proc.info["cmdline"] or []
        if "anime_tools.gui" not in args or "--home" not in args:
            continue
        try:
            home = args[args.index("--home") + 1]
            if Path(home).resolve() != ROOT:
                continue
            for conn in proc.net_connections(kind="tcp"):
                if conn.status == psutil.CONN_LISTEN and conn.laddr.ip == "127.0.0.1":
                    return f"http://127.0.0.1:{conn.laddr.port}"
        except (IndexError, OSError, psutil.Error):
            continue
    return None


def _endpoint(handler):
    """Keep settings, filesystem work, stage imports and daemon calls off the loop."""
    @wraps(handler)
    async def route(request):
        try:
            params = await request.json() if request.method == "POST" else dict(request.query)
            if not isinstance(params, dict):
                raise TypeError("Expected a JSON object")
            result = await asyncio.to_thread(handler, params)
        except gui_daemon.DaemonUnavailable as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=503)
        except FileNotFoundError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=404)
        except (ValueError, TypeError) as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
        if isinstance(result, web.Response):
            return result
        return web.json_response({"ok": True, **result})

    return route


def _captioned(row: dict) -> bool:
    return any(row["captions"].get(kind) for kind in ds.CAPTION_KINDS)


def _state() -> dict:
    saved = _settings()
    roots = _roots(saved)
    listing = ds.list_items(roots)
    rows = listing["items"]
    bindings = _bindings(roots, saved)
    schemas = stages.load_schemas()
    url = _external_url()
    return {
        "roots": bindings.roots,
        "summary": {
            "total": listing["total"],
            "captioned": sum(_captioned(r) for r in rows),
            "excluded": sum(r["excluded"] for r in rows),
            "masked": sum(r["mask"] for r in rows),
        },
        "truncated": listing.get("truncated", False),
        "export_stale": atp.export_is_stale(ROOT),
        "external_running": bool(url),
        "external_url": url,
        "stages": [stages.resolved_schema(schemas[s.id], bindings) for s in stages.STAGES],
    }


@_endpoint
def handle_state(_params):
    return _state()


@_endpoint
def handle_roots(body):
    src = body.get("src")
    if not isinstance(src, str) or not src.strip():
        raise ValueError("src is required")
    source = _within(ROOT / Path(src.strip()).expanduser(), ROOT)
    if source.exists() and not source.is_dir():
        raise ValueError("src must be a directory")
    atp.seed_settings(source, home=ROOT)
    return _state()


def _image(roots: ds.Roots, raw: str) -> Path:
    if not isinstance(raw, str):
        raise TypeError("rel is required")
    rel = Path(rel_key(raw))
    if rel.suffix not in IMAGE_EXTENSIONS:
        raise ValueError("Expected an image path")
    if not _within(roots.src / rel, roots.src).is_file():
        raise FileNotFoundError(f"Image not found: {rel}")
    return rel


def _page_row(roots: ds.Roots, row: dict) -> dict:
    rel = _image(roots, row["rel"])
    preview = ""
    if _captioned(row):
        paths = ds.caption_paths(roots, rel)
        kind = next(k for k in ds.CAPTION_KINDS if row["captions"][k])
        path = _within(paths[kind], roots.src, roots.master, roots.dst)
        with path.open(encoding="utf-8", errors="replace") as caption:
            preview = caption.read(240).strip()
    try:
        with Image.open(roots.src / rel) as image:
            w, h = image.size
    except (OSError, ValueError):
        w = h = None
    return {
        **row, "has_caption": _captioned(row), "caption_preview": preview,
        "has_mask": row["mask"], "w": w, "h": h,
    }


@_endpoint
def handle_items(params):
    offset = max(0, int(params.get("offset", 0)))
    limit = min(200, max(1, int(params.get("limit", 60))))
    filters = {
        "all": lambda r: True,
        "captioned": _captioned,
        "uncaptioned": lambda r: not _captioned(r),
        "excluded": lambda r: r["excluded"],
        "masked": lambda r: r["mask"],
    }
    match = filters.get(params.get("filter", "all"))
    if match is None:
        raise ValueError("Unknown dataset filter")
    roots = _roots(_settings())
    listing = ds.list_items(roots, query=params.get("q", ""))
    rows = [r for r in listing["items"] if match(r)]
    return {
        "total": listing["total"], "filtered": len(rows), "offset": offset, "limit": limit,
        "truncated": listing.get("truncated", False),
        "items": [_page_row(roots, r) for r in rows[offset:offset + limit]],
    }


def _checked_item(roots: ds.Roots, raw: str) -> Path:
    rel = _image(roots, raw)
    for path in ds.caption_paths(roots, rel).values():
        _within(path, roots.src, roots.master, roots.dst)
    for path in (ds.ocr_path(roots, rel), ds.mask_path(roots, rel)):
        if path:
            _within(path, roots.workspace, roots.out, roots.masks)
    return rel


@_endpoint
def handle_item(params):
    roots = _roots(_settings())
    rel = _checked_item(roots, params.get("rel")).as_posix()
    detail = ds.item_detail(roots, rel)
    version = next((v for v in detail["versions"] if v["editable"] and v["exists"]), None)
    # item_detail already calls ocr_lines and parses each existing version.
    return {
        "rel": rel, "detail": detail,
        "parsed": version["parsed"] if version else ds.parsed_caption(""),
        "ocr": detail["ocr"], "has_mask": detail["mask"] is not None,
    }


@_endpoint
def handle_thumb(params):
    roots = _roots(_settings())
    rel = _image(roots, params.get("rel"))
    size = min(512, max(64, int(params.get("size", 224))))
    kind = params.get("kind", "image")
    if kind == "mask":
        mask = ds.mask_path(roots, rel)
        if mask is None:
            raise FileNotFoundError("No mask for this image")
        path = _within(mask, roots.masks, roots.out / "masks")
        return web.Response(body=path.read_bytes(), content_type="image/png")
    if kind != "image":
        raise ValueError("Expected kind=image or kind=mask")
    try:
        data = ds.thumbnail(str(roots.src / rel), size)
    except OSError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=415)
    return web.Response(body=data, content_type="image/webp")


@_endpoint
def handle_caption(body):
    roots = _roots(_settings())
    rel = _checked_item(roots, body.get("rel"))
    kind = body.get("kind", ds.CAPTION_KINDS[0])
    if kind not in ds.CAPTION_KINDS or not isinstance(body.get("text"), str):
        raise ValueError("Expected a writable caption kind and text")
    _within(ds.caption_write_path(roots, rel, kind), roots.master, roots.dst)
    detail = ds.write_caption(roots, rel.as_posix(), kind, body["text"])
    return {"rel": rel.as_posix(), "detail": detail}


@_endpoint
def handle_exclude(body):
    roots = _roots(_settings())
    rel = _checked_item(roots, body.get("rel")).as_posix()
    excluded, note = body.get("excluded"), body.get("note") or ""
    if not isinstance(excluded, bool) or not isinstance(note, str):
        raise TypeError("Expected a boolean excluded and an optional note")
    result = ds.set_excluded(roots, rel, excluded=excluded, note=note)
    return {"rel": rel, "excluded": result["row"]["excluded"]}


@_endpoint
def handle_stage_run(body):
    stage_id = body.get("stage_id")
    stage = stages.BY_ID.get(stage_id)
    if stage is None:
        raise FileNotFoundError("Unknown curation stage")
    schema = stages.load_schemas()[stage_id]
    if not schema["available"]:
        raise ValueError(schema["error"])
    values, apply = body.get("values", {}), body.get("apply", False)
    if not isinstance(values, dict) or not isinstance(apply, bool):
        raise TypeError("Expected a values object and boolean apply")
    saved = _settings()
    bindings = _bindings(_roots(saved), saved)
    form = stages.form_values(schema["fields"], values)
    for field in schema["fields"]:
        value = form.get(field["dest"])
        if field["path"] and field["kind"] == "str" and value:
            for path in value if isinstance(value, list) else [value]:
                _within(ROOT / Path(path).expanduser(), ROOT)
    args = stages.build_argv(schema, form, bindings, apply=apply)
    argv = [sys.executable, "-m", stage.module, *args]
    result = gui_daemon.submit_command(
        label=f"curation:{stage_id}", argv=argv, extra_env={"ANIME_TOOLS_HOME": str(ROOT)}
    )
    return {"job_id": extract_job_id(result), "stage_id": stage_id, "argv": argv}


def register(app: web.Application) -> None:
    app.router.add_get("/api/curation/state", handle_state)
    app.router.add_post("/api/curation/roots", handle_roots)
    app.router.add_get("/api/curation/items", handle_items)
    app.router.add_get("/api/curation/item", handle_item)
    app.router.add_get("/api/curation/thumb", handle_thumb)
    app.router.add_post("/api/curation/caption", handle_caption)
    app.router.add_post("/api/curation/exclude", handle_exclude)
    app.router.add_post("/api/curation/stage/run", handle_stage_run)
