"""System routes: health, GPU telemetry, settings, i18n, explanations, guidebook,
MCP snippets, debug report, and GitHub release check."""

from __future__ import annotations

import asyncio
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
import urllib.request

import psutil
from aiohttp import web

from gui.core import config_io, discovery, presets
from gui.core.debug_report import build_debug_report
from gui.core.model_paths import ModelPaths, disk_info, existing_dir, validated_paths
from gui.core.paths import ROOT, get_setting, read_gui_settings, set_setting
from gui.core.probes import count_preprocess_caches, guidebook_path, mcp_snippets
from gui.explanations import (
    _NOT_MERGEABLE,
    _guide,
    _read_fields,
    _read_preprocess_fields,
    _read_stage_fields,
    method_overview,
    preprocess_guide,
)
from gui.i18n import available_languages, current_language, save_language, set_language
from gui.jobs import daemon as gui_daemon
from gui.moss import plans
from gui.moss import strings as moss_i18n
from gui.qwen21 import strings as qwen_i18n
from library import downloads as DL
from library.env import resolve_under_home
from library.qwen21 import requests as qwen_req
from library.qwen21 import scan as qwen_scan

_GPU_CACHE: dict = {"ts": 0.0, "data": None}
_HOST_CACHE: dict = {"ts": 0.0, "data": None}
_GPU_QUERY = (
    "utilization.gpu,utilization.memory,memory.used,memory.total,temperature.gpu,"
    "power.draw,power.limit,clocks.gr,fan.speed,name"
)
_GITHUB_API_LATEST = (
    "https://api.github.com/repos/sorryhyun/anima_lora/releases/latest"
)
_SETTINGS_DEFAULTS = {
    "theme": "dark",
    "language": "cn",
    "model_mode": "anima",
    "hardware_preset": "",
    "moss_hardware_preset": presets.MOSS_DEFAULT,
    "qwen_hardware_preset": presets.QWEN_DEFAULT,
    "models_root": "",
    "asset_paths": {},
    "mascots_enabled": True,
    "mascot_overrides": {},
    "show_field_hints": False,
    "debug_mode": False,
}


def _number(raw: str) -> float | None:
    try:
        value = float(raw)
        return round(value, 1) if math.isfinite(value) else None
    except ValueError:
        return None


async def _poll_gpu() -> list[dict]:
    now = time.monotonic()
    if _GPU_CACHE["data"] is not None and (now - _GPU_CACHE["ts"]) < 2.0:
        return _GPU_CACHE["data"]
    try:
        proc = await asyncio.create_subprocess_exec(
            "nvidia-smi",
            f"--query-gpu={_GPU_QUERY}",
            "--format=csv,noheader,nounits",
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        try:
            stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=3.0)
        except TimeoutError:
            proc.kill()
            await proc.wait()
            raise
        if proc.returncode != 0:
            _GPU_CACHE.update(ts=now, data=[])
            return []
        gpus: list[dict] = []
        for idx, line in enumerate(
            ln.strip() for ln in stdout.decode("utf-8", "replace").splitlines() if ln.strip()
        ):
            parts = line.split(",", 9)
            if len(parts) != 10:
                continue
            util, mem, used, total, temp, draw, limit, clock, fan = map(_number, parts[:9])
            gpus.append({
                "index": idx, "name": parts[9].strip(), "util_pct": util, "mem_util_pct": mem,
                "vram_used_mb": used, "vram_total_mb": total,
                "vram_used_gb": round(used / 1024, 2) if used is not None else None,
                "vram_total_gb": round(total / 1024, 2) if total is not None else None,
                "vram_pct": round(used * 100 / total, 1) if total and used is not None else None,
                "temp_c": temp, "power_draw_w": draw, "power_limit_w": limit,
                "clock_gr_mhz": clock, "fan_pct": fan,
            })
        _GPU_CACHE.update(ts=now, data=gpus)
        return gpus
    except Exception:  # noqa: BLE001
        _GPU_CACHE.update(ts=now, data=[])
        return []


def _git_short_head() -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=ROOT,
            stderr=subprocess.DEVNULL,
            timeout=2,
        )
        return out.decode("utf-8", "replace").strip()
    except Exception:  # noqa: BLE001
        return "unknown"


async def handle_health(_request: web.Request) -> web.Response:
    has_torch = importlib.util.find_spec("torch") is not None
    daemon_running = await asyncio.to_thread(gui_daemon.is_running)
    return web.json_response(
        {
            "ok": True,
            "root": str(ROOT),
            "python": f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}",
            "commit": _git_short_head(),
            "has_torch": has_torch,
            "daemon_running": daemon_running,
            "mode": get_setting("model_mode", "anima"),
        }
    )


async def handle_gpu(_request: web.Request) -> web.Response:
    gpus = await _poll_gpu()
    return web.json_response({"ok": True, "gpus": gpus})


def _host_telemetry() -> dict:
    settings = read_gui_settings()
    models = ModelPaths(settings)
    directory = models.directory
    mem, swap = psutil.virtual_memory(), psutil.swap_memory()
    try:
        freq = psutil.cpu_freq()
    except (AttributeError, NotImplementedError, OSError, psutil.Error):
        freq = None
    gb = 1024**3
    src = ROOT / (settings.get("source_image_dir") or "image_dataset")
    caches = count_preprocess_caches(config_io.default_lora_cache_dir())
    assets = DL.full_catalog()
    qwen_saved = settings.get("qwen21_t2i") or {}
    qwen_cache_dir = resolve_under_home(
        (qwen_saved.get("cache") or {}).get("out") or qwen_req.CacheRequest().out
    )
    qwen_counts = qwen_scan.cache_counts(qwen_cache_dir)
    qwen_model_dir = qwen_req.resolve_model_dir(
        (qwen_saved.get("train") or {}).get("model_dir")
        or (qwen_saved.get("cache") or {}).get("model_dir")
        or None
    )
    return {
        "cpu": {"pct": psutil.cpu_percent(interval=None), "cores_physical": psutil.cpu_count(logical=False),
                "cores_logical": psutil.cpu_count(logical=True), "freq_mhz": freq.current if freq else None},
        "memory": {"used_gb": round(mem.used / gb, 2), "total_gb": round(mem.total / gb, 2), "pct": mem.percent,
                   "swap_used_gb": round(swap.used / gb, 2), "swap_total_gb": round(swap.total / gb, 2),
                   "swap_pct": swap.percent},
        "disks": {
            "workspace": {"path": str(ROOT), **disk_info(ROOT)},
            "models": {"path": str(directory), **disk_info(directory),
                       "same_mount": ROOT.stat().st_dev == existing_dir(directory).stat().st_dev},
        },
        "summary": {
            "dataset_images": len(discovery._imgs(src)),
            "anima_latents": caches["latents"], "anima_te": caches["te"], "anima_pe": caches["pe"],
            "moss_cached": plans.moss_cached_samples(settings),
            "qwen_cached": qwen_counts.samples,
            "qwen_model_ready": (qwen_model_dir / "model_index.json").is_file(),
            "installed_assets": sum(models.resolve(a).installed for a in assets), "total_assets": len(assets),
        },
    }


async def handle_telemetry(_request: web.Request) -> web.Response:
    if _HOST_CACHE["data"] is None or time.monotonic() - _HOST_CACHE["ts"] >= 2.0:
        host, gpus = await asyncio.gather(asyncio.to_thread(_host_telemetry), _poll_gpu())
        _HOST_CACHE.update(ts=time.monotonic(), data=host)
    else:
        host, gpus = _HOST_CACHE["data"], await _poll_gpu()
    return web.json_response({"ok": True, "gpus": gpus, **host})


async def handle_presets(request: web.Request) -> web.Response:
    response = {"ok": True}
    try:
        if request.method == "POST":
            body = await request.json()
            if not isinstance(body, dict):
                raise ValueError("Expected an object")
            response["preset"] = await asyncio.to_thread(presets.update, body.get("line"), body.get("id"), body)
        elif request.method == "DELETE":
            line, key = request.match_info["line"], request.match_info["preset_id"]
            await asyncio.to_thread(presets.update, line, key)
            setting = (
                "hardware_preset"
                if line == "anima"
                else "qwen_hardware_preset"
                if line == "qwen"
                else "moss_hardware_preset"
            )
            if get_setting(setting) == key:
                set_setting(setting, _SETTINGS_DEFAULTS[setting])
        return web.json_response({**response, **await asyncio.to_thread(presets.catalog)})
    except KeyError:
        return web.json_response({"ok": False, "error": "Preset not found"}, status=404)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def handle_get_settings(_request: web.Request) -> web.Response:
    raw = read_gui_settings()
    merged = {**_SETTINGS_DEFAULTS, **raw}
    # Normalize legacy sepia/light/dark names if present
    if merged.get("theme") not in ("dark", "light", "system"):
        merged["theme"] = "dark"
    if merged.get("language") not in available_languages():
        merged["language"] = "cn"
    if merged.get("model_mode") not in ("anima", "moss", "qwen"):
        merged["model_mode"] = "anima"
    return web.json_response({"ok": True, "settings": merged})


async def handle_patch_settings(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        return web.json_response({"ok": False, "error": "body must be object"}, status=400)
    try:
        body.update(validated_paths(body))
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    for k, v in body.items():
        if k == "language" and v in available_languages():
            save_language(v)
        elif k == "debug_mode":
            set_setting("debug_mode", bool(v))
            if v:
                os.environ["ANIMA_DEBUG"] = "1"
            else:
                os.environ.pop("ANIMA_DEBUG", None)
        else:
            set_setting(k, v)
    return await handle_get_settings(request)


async def handle_i18n(request: web.Request) -> web.Response:
    lang = request.query.get("lang") or get_setting("language", "cn")
    if lang not in available_languages():
        lang = "cn"
    set_language(lang)

    # Load upstream Anima i18n table
    from gui.i18n import TRANSLATIONS

    strings = {**TRANSLATIONS.get("en", {}), **TRANSLATIONS.get(lang, {})}

    fields_en = _read_fields("en")
    fields_loc = _read_fields(lang) if lang != "en" else {}
    pp_en = _read_preprocess_fields("en")
    pp_loc = _read_preprocess_fields(lang) if lang != "en" else {}
    stage_en = _read_stage_fields("en")
    stage_loc = _read_stage_fields(lang) if lang != "en" else {}

    stage_fields = stage_en.copy()
    for key, local in stage_loc.items():
        base = stage_en.get(key, {})
        merged = {**base, **{k: v for k, v in local.items() if v}}
        if "choices" in base or "choices" in local:
            merged["choices"] = {
                **base.get("choices", {}),
                **{k: v for k, v in (local.get("choices") or {}).items() if v},
            }
        stage_fields[key] = merged

    def line_fields(table):
        base = {k: {"label": v[0], "help": v[1]} for k, v in table.get("en", {}).items()}
        loc = {k: {"label": v[0], "help": v[1]} for k, v in table.get(lang, {}).items()}
        return {**base, **loc}

    return web.json_response(
        {
            "ok": True,
            "lang": lang,
            "available": list(available_languages()),
            "strings": strings,
            "moss_strings": {**moss_i18n.UI.get("en", {}), **moss_i18n.UI.get(lang, {})},
            "moss_fields": {k: {"label": v[0], "help": v[1]} for k, v in moss_i18n.FIELDS.get(lang, {}).items()},
            "moss_fields_generate": {k: {"label": v[0], "help": v[1]} for k, v in moss_i18n.FIELDS_GENERATE.get(lang, {}).items()},
            "qwen_strings": {**qwen_i18n.UI.get("en", {}), **qwen_i18n.UI.get(lang, {})},
            "qwen_fields": line_fields(qwen_i18n.FIELDS),
            "qwen_fields_generate": line_fields(qwen_i18n.FIELDS_GENERATE),
            "field_help": {**fields_en, **fields_loc},
            "preprocess_field_help": {**fields_en, **pp_en, **fields_loc, **pp_loc},
            "stage_fields": stage_fields,
        }
    )


async def handle_method_explanation(request: web.Request) -> web.Response:
    name = request.match_info["name"]
    lang = request.query.get("lang") or current_language()
    if lang in available_languages():
        set_language(lang)
    if name == "preprocess":
        html_doc = preprocess_guide()
    else:
        html_doc = method_overview(name)
        if html_doc is not None and request.query.get("overview") != "1" and name in _NOT_MERGEABLE:
            html_doc = f"{_guide('_not_mergeable')}{html_doc}"
    if html_doc is None:
        return web.json_response({"ok": False, "error": f"No guide for {name}"}, status=404)
    return web.json_response({"ok": True, "name": name, "lang": lang, "html": html_doc})


async def handle_guidebook(request: web.Request) -> web.Response:
    mode = request.query.get("mode", "anima")
    lang = request.query.get("lang") or get_setting("language", "cn")
    books = ["quickstart", "anima", "moss", "qwen", "architecture"]
    if mode not in books:
        return web.json_response({"ok": False, "error": "Unknown guidebook", "available_books": books}, status=400)
    if lang not in available_languages():
        lang = "en"

    def read_book():
        directory = ROOT / "docs" / "web-guide"
        for code in dict.fromkeys((lang, "en")):
            path = directory / code / f"{mode}.md"
            if path.is_file():
                return path, "web-guide", path.read_text(encoding="utf-8")
        if mode in ("quickstart", "qwen", "architecture"):
            raise FileNotFoundError(f"No {mode} guidebook available")
        path = guidebook_path(mode=mode, lang=lang)
        return path, "legacy", path.read_text(encoding="utf-8")

    try:
        path, source, markdown = await asyncio.to_thread(read_book)
    except OSError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=404)
    rel = path.relative_to(ROOT).as_posix()
    return web.json_response(
        {
            "ok": True, "mode": mode, "lang": lang, "path": rel, "markdown": markdown,
            "available_books": books, "source": source,
        }
    )


async def handle_mcp(_request: web.Request) -> web.Response:
    return web.json_response({"ok": True, **mcp_snippets()})


async def handle_debug_report(_request: web.Request) -> web.Response:
    report = await asyncio.to_thread(build_debug_report)
    return web.json_response({"ok": True, "report": report})


async def handle_update_check(_request: web.Request) -> web.Response:
    def _check() -> dict:
        local_head = _git_short_head()
        try:
            req = urllib.request.Request(
                _GITHUB_API_LATEST,
                headers={"User-Agent": "anima-lora-kohaku-ui"},
            )
            with urllib.request.urlopen(req, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            return {
                "ok": True,
                "local_commit": local_head,
                "latest_tag": data.get("tag_name"),
                "latest_name": data.get("name"),
                "url": data.get("html_url"),
                "published_at": data.get("published_at"),
                "notes": (data.get("body") or "")[:3000],
            }
        except Exception as exc:  # noqa: BLE001
            return {
                "ok": True,
                "local_commit": local_head,
                "latest_tag": None,
                "offline_note": str(exc),
            }

    return web.json_response(await asyncio.to_thread(_check))


async def handle_browse_dirs(request: web.Request) -> web.Response:
    """List immediate subdirectories under ROOT (or a repo-relative path) for folder pickers."""
    rel = (request.query.get("path") or "").strip()
    base = (ROOT / rel).resolve() if rel else ROOT.resolve()
    try:
        base.relative_to(ROOT.resolve())
    except ValueError:
        base = ROOT.resolve()
    if not base.is_dir():
        return web.json_response({"ok": True, "path": rel, "dirs": [], "files": []})
    dirs: list[str] = []
    files: list[str] = []
    for entry in sorted(base.iterdir(), key=lambda p: p.name.lower()):
        if entry.name.startswith("."):
            continue
        r = entry.relative_to(ROOT).as_posix()
        if entry.is_dir():
            dirs.append(r)
        else:
            files.append(r)
    return web.json_response(
        {
            "ok": True,
            "path": base.relative_to(ROOT).as_posix() if base != ROOT.resolve() else "",
            "dirs": dirs[:200],
            "files": files[:200],
        }
    )


def register(app: web.Application) -> None:
    app.router.add_get("/api/health", handle_health)
    app.router.add_get("/api/gpu", handle_gpu)
    app.router.add_get("/api/system/telemetry", handle_telemetry)
    app.router.add_get("/api/presets", handle_presets)
    app.router.add_post("/api/presets", handle_presets)
    app.router.add_delete("/api/presets/{line}/{preset_id}", handle_presets)
    app.router.add_get("/api/settings", handle_get_settings)
    app.router.add_patch("/api/settings", handle_patch_settings)
    app.router.add_get("/api/i18n", handle_i18n)
    app.router.add_get("/api/explanations/method/{name}", handle_method_explanation)
    app.router.add_get("/api/guidebook", handle_guidebook)
    app.router.add_get("/api/mcp", handle_mcp)
    app.router.add_get("/api/debug-report", handle_debug_report)
    app.router.add_get("/api/update/check", handle_update_check)
    app.router.add_get("/api/fs/list", handle_browse_dirs)
