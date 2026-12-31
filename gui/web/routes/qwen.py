"""Qwen-Image-2.1 routes: cache, LoRA train, and A/B test generation.

Uses ``library.qwen21.requests`` (torch-free) and submits all GPU jobs via
``anima_daemon`` with ``stall_timeout=900`` to accommodate large checkpoint/TE loads.
"""

from __future__ import annotations

import asyncio
import dataclasses
import sys

from aiohttp import web

from gui.core import presets
from gui.core.paths import ROOT, get_setting, set_setting
from gui.core.submit import clean_snapshot
from gui.jobs import daemon as gui_daemon
from gui.web.routes._line_helpers import (
    build_size_preview,
    coerce_for_cls,
    list_test_runs,
    qwen_target_size,
    request_schema,
)
from gui.web.routes.daemon import extract_job_id, schedule
from library.env import resolve_under_home
from library.qwen21 import requests as qr
from library.qwen21 import scan as qs

SETTINGS_KEY = "qwen21_t2i"
STALL_TIMEOUT = 900.0


def _model_probe(model_dir: str | None) -> tuple[bool, str]:
    resolved = qr.resolve_model_dir(model_dir or None)
    return (resolved / "model_index.json").is_file(), str(resolved)


async def handle_qwen_state(_request: web.Request) -> web.Response:
    def _build() -> dict:
        saved = get_setting(SETTINGS_KEY, {}) or {}
        cache_vals = {**dataclasses.asdict(qr.CacheRequest()), **(saved.get("cache") or {})}
        train_vals = {**dataclasses.asdict(qr.TrainRequest()), **(saved.get("train") or {})}
        test_vals = {**dataclasses.asdict(qr.GenerateRequest()), **(saved.get("test") or {})}

        scan_info = {}
        try:
            src_p = resolve_under_home(cache_vals.get("src") or qr.CacheRequest().src)
            out_p = resolve_under_home(cache_vals.get("out") or qr.CacheRequest().out)
            cs = qs.scan(src_p, out_p)
            scan_info = dataclasses.asdict(cs) if dataclasses.is_dataclass(cs) else {}
        except Exception:  # noqa: BLE001
            scan_info = {}

        model_ready, model_dir_resolved = _model_probe(
            train_vals.get("model_dir") or cache_vals.get("model_dir")
        )
        test_out = resolve_under_home(
            test_vals.get("out_dir") or qr.GenerateRequest().out_dir
        )
        return {
            "ok": True,
            "hardware_preset": get_setting("qwen_hardware_preset", presets.QWEN_DEFAULT),
            "model_ready": model_ready,
            "model_dir_resolved": model_dir_resolved,
            "schemas": {
                "cache": request_schema(qr.CacheRequest),
                "train": request_schema(qr.TrainRequest),
                "test": request_schema(qr.GenerateRequest),
            },
            "values": {
                "cache": cache_vals,
                "train": train_vals,
                "test": test_vals,
            },
            "scan": scan_info,
            "test_runs": list_test_runs(test_out, qwen_manifest=True),
        }

    return web.json_response(await asyncio.to_thread(_build))


async def handle_qwen_save(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        return web.json_response({"ok": False, "error": "Expected an object"}, status=400)
    saved = dict(get_setting(SETTINGS_KEY, {}) or {})
    for part in ("cache", "train", "test"):
        if part in body and isinstance(body[part], dict):
            saved[part] = body[part]
    set_setting(SETTINGS_KEY, saved)
    return web.json_response({"ok": True, "saved": saved})


async def _submit_qwen(body: dict) -> web.Response:
    if not isinstance(body, dict):
        raise TypeError("Expected an object")
    timing = schedule(body)
    action = body.get("action")
    cache_vals = dict(body.get("cache") or {})
    train_vals = dict(body.get("train") or {})
    test_vals = dict(body.get("test") or {})

    jobs_to_submit: list[tuple[str, qr.Request]] = []
    if action in ("cache", "chain"):
        creq = coerce_for_cls(qr.CacheRequest, cache_vals)
        src_p = resolve_under_home(creq.src)
        if src_p.is_dir():
            dupes = await asyncio.to_thread(
                lambda: qs.duplicate_stems(qs.find_images(src_p))
            )
            if dupes:
                sample = ", ".join(sorted(dupes)[:5])
                raise ValueError(
                    f"Duplicate file stems under {creq.src} ({len(dupes)}): {sample}. "
                    "Qwen-Image-2.1 caches flat by stem; rename duplicate files first."
                )
        jobs_to_submit.append(("qwen21-cache", creq))
        if action == "chain" and not train_vals.get("cache"):
            train_vals["cache"] = creq.out

    if action in ("train", "chain"):
        treq = coerce_for_cls(qr.TrainRequest, train_vals)
        jobs_to_submit.append(("qwen21-train", treq))

    if action == "test":
        if not test_vals.get("lora") and train_vals.get("output"):
            test_vals["lora"] = train_vals["output"]
        greq = coerce_for_cls(qr.GenerateRequest, test_vals)
        jobs_to_submit.append(("qwen21-test", greq))

    if not jobs_to_submit:
        raise ValueError(f"Unknown Qwen action: {action}")

    meta = {key: body[key] for key in ("preset",) if body.get(key)}
    submitted = []
    try:
        for label, req in jobs_to_submit:
            result = await asyncio.to_thread(
                gui_daemon.submit_command,
                label=label,
                argv=[sys.executable, str(ROOT / req.SCRIPT), *req.to_argv()],
                config_snapshot=clean_snapshot({**dataclasses.asdict(req), **meta}),
                stall_timeout=STALL_TIMEOUT,
                **timing,
            )
            submitted.append({"job_id": extract_job_id(result), "label": label})
        return web.json_response({"ok": True, "jobs": submitted})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_qwen_run(request: web.Request) -> web.Response:
    try:
        return await _submit_qwen(await request.json())
    except (ValueError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def submit_pipeline(body: dict) -> web.Response:
    preset = body.get("preset") or get_setting("qwen_hardware_preset") or presets.QWEN_DEFAULT
    catalog = await asyncio.to_thread(presets.catalog)
    hardware = next((row["values"] for row in catalog["qwen"] if row["id"] == preset), None)
    if hardware is None:
        raise ValueError(f"Unknown Qwen preset: {preset}")
    saved = get_setting(SETTINGS_KEY, {}) or {}
    cache = {**(saved.get("cache") or {}), **hardware}
    train = {**(saved.get("train") or {}), **hardware}
    if body.get("algo"):
        train["algo"] = body["algo"]
    if body.get("src"):
        cache["src"] = body["src"]
    if body.get("cache"):
        cache["out"] = train["cache"] = body["cache"]
    if body.get("output"):
        train["output"] = body["output"]
    return await _submit_qwen(
        {
            **schedule(body),
            "action": "chain" if body.get("chain_cache") else "train",
            "preset": preset,
            "cache": cache,
            "train": train,
        }
    )


async def handle_qwen_preview(request: web.Request) -> web.Response:
    body = await request.json()
    src_str = str(body.get("source_dir") or qr.CacheRequest().src).strip()
    try:
        resolution = max(256, int(body.get("resolution") or qr.CacheRequest().resolution))
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "error": "resolution must be an integer"}, status=400)
    limit = min(int(body.get("limit") or 24), 60)

    def _build() -> dict:
        src_p = resolve_under_home(src_str)
        if not src_p.is_dir():
            return {"ok": True, "source_dir": src_str, "total_images": 0, "buckets": {}, "items": []}
        images = qs.find_images(src_p)
        return build_size_preview(images, src_str, resolution, qwen_target_size, limit=limit)

    return web.json_response(await asyncio.to_thread(_build))


def register(app: web.Application) -> None:
    app.router.add_get("/api/qwen/state", handle_qwen_state)
    app.router.add_post("/api/qwen/save", handle_qwen_save)
    app.router.add_post("/api/qwen/preview", handle_qwen_preview)
    app.router.add_post("/api/qwen/run", handle_qwen_run)
