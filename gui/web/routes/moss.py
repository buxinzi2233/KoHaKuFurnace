"""MOSS-Image routes: t2i (cache / train / test) and i2i (stage / cache / train / test)."""

from __future__ import annotations

import asyncio
import dataclasses
import sys
from pathlib import Path

from aiohttp import web

from gui.core import presets
from gui.core.model_paths import apply_moss_custom_paths
from gui.core.paths import ROOT, get_setting, set_setting
from gui.core.submit import clean_snapshot
from gui.jobs import daemon as gui_daemon
from gui.moss import plans as moss_plans
from gui.web.routes._line_helpers import build_size_preview as _build_size_preview
from gui.web.routes._line_helpers import coerce_for_cls as _coerce_for_cls
from gui.web.routes._line_helpers import list_test_runs as _list_test_runs
from gui.web.routes._line_helpers import moss_target_size as _moss_target_size
from gui.web.routes._line_helpers import request_schema as _request_schema
from gui.web.routes.daemon import extract_job_id, schedule
from library.env import resolve_under_home
from library.moss import requests as mr
from library.moss import scan as ms


def _list_moss_test_runs(base_dir: Path, limit: int = 12) -> list[dict]:
    return _list_test_runs(
        base_dir, limit=limit, manifest_reader=moss_plans.test_manifest_records
    )


async def handle_t2i_state(_request: web.Request) -> web.Response:
    def _build() -> dict:
        saved = get_setting(moss_plans.T2I_SETTINGS_KEY, {}) or {}
        cache_defaults = dataclasses.asdict(mr.CacheRequest())
        train_defaults = dataclasses.asdict(mr.TrainRequest())
        gen_defaults = dataclasses.asdict(mr.GenerateRequest())

        cache_vals = {**cache_defaults, **(saved.get("cache") or {})}
        train_vals = {**train_defaults, **(saved.get("train") or {})}
        gen_vals = {**gen_defaults, **(saved.get("test") or {})}

        scan_info = {}
        try:
            src_p = resolve_under_home(cache_vals.get("src") or mr.CacheRequest().src)
            out_p = resolve_under_home(cache_vals.get("out") or mr.CacheRequest().out)
            cs = ms.scan(src_p, out_p)
            scan_info = dataclasses.asdict(cs) if dataclasses.is_dataclass(cs) else {}
        except Exception:  # noqa: BLE001
            scan_info = {}

        test_out = resolve_under_home(gen_vals.get("out_dir") or mr.GenerateRequest().out_dir)
        return {
            "ok": True,
            "hardware_preset": get_setting("moss_hardware_preset", presets.MOSS_DEFAULT),
            "schemas": {
                "cache": _request_schema(mr.CacheRequest, task_filter="t2i"),
                "train": _request_schema(mr.TrainRequest, task_filter="t2i"),
                "test": _request_schema(mr.GenerateRequest, task_filter="t2i"),
            },
            "values": {
                "cache": cache_vals,
                "train": train_vals,
                "test": gen_vals,
            },
            "plans": {
                "train": moss_plans.train_plans(),
                "test": moss_plans.generate_plans(),
            },
            "recipes": [
                {"key": k, "config": cfg, "markers": list(m)}
                for k, cfg, m in moss_plans.RECIPES
            ],
            "active_recipe": moss_plans.match_recipe(train_vals),
            "teacher_cache_needed": moss_plans.teacher_cache_needed(
                train_vals, cache_vals
            ),
            "scan": scan_info,
            "test_runs": _list_moss_test_runs(test_out),
        }

    return web.json_response(await asyncio.to_thread(_build))


async def handle_t2i_save(request: web.Request) -> web.Response:
    body = await request.json()
    saved = dict(get_setting(moss_plans.T2I_SETTINGS_KEY, {}) or {})
    for part in ("cache", "train", "test"):
        if part in body and isinstance(body[part], dict):
            saved[part] = body[part]
    set_setting(moss_plans.T2I_SETTINGS_KEY, saved)
    return web.json_response({"ok": True, "saved": saved})


async def handle_t2i_recipe(request: web.Request) -> web.Response:
    body = await request.json()
    key = body.get("recipe")
    try:
        patch = await asyncio.to_thread(moss_plans.recipe_patch, key)
    except KeyError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    needed = await asyncio.to_thread(
        moss_plans.teacher_cache_needed, {**(body.get("train") or {}), **patch}, body.get("cache") or {}
    )
    return web.json_response({"ok": True, "recipe": key, "patch": patch, "teacher_cache_needed": needed})


async def submit_pipeline(body: dict) -> web.Response:
    recipe = body.get("recipe") or "lora"
    preset = body.get("preset") or get_setting("moss_hardware_preset") or presets.MOSS_DEFAULT
    catalog = await asyncio.to_thread(presets.catalog)
    hardware = next((row["values"] for row in catalog["moss"] if row["id"] == preset), None)
    if hardware is None:
        raise ValueError(f"Unknown MOSS preset: {preset}")
    train = {**await asyncio.to_thread(moss_plans.recipe_patch, recipe), **hardware}
    cache = dict(hardware)
    if body.get("src"):
        cache["src"] = body["src"]
    if body.get("cache"):
        cache["out"] = train["cache"] = body["cache"]
    if body.get("output"):
        train["output"] = body["output"]
    return await _submit_t2i({
        **schedule(body), "action": "chain" if body.get("chain_cache") else "train",
        "recipe": recipe, "preset": preset, "cache": cache, "train": train,
    })


async def handle_t2i_run(request: web.Request) -> web.Response:
    try:
        return await _submit_t2i(await request.json())
    except (ValueError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def _submit_t2i(body: dict) -> web.Response:
    if not isinstance(body, dict):
        raise TypeError("Expected an object")
    timing = schedule(body)
    action = body.get("action")
    cache_vals = apply_moss_custom_paths(body.get("cache") or {})
    train_vals = apply_moss_custom_paths(body.get("train") or {})
    jobs_to_submit = []
    if action in ("cache", "chain"):
        req = _coerce_for_cls(mr.CacheRequest, cache_vals)
        jobs_to_submit.append(("moss-cache", req))
        if action == "chain" and not train_vals.get("cache"):
            train_vals["cache"] = req.out
    if action in ("train", "chain"):
        treq = _coerce_for_cls(mr.TrainRequest, train_vals)
        if await asyncio.to_thread(moss_plans.teacher_cache_needed, train_vals, cache_vals):
            cached_te, cached_te_file = await asyncio.to_thread(
                ms.cache_text_encoder, resolve_under_home(treq.cache)
            )
            explicit_te = str(cache_vals.get("text_encoder") or "")
            explicit_te_file = str(cache_vals.get("te_file") or "")
            te_name = explicit_te or cached_te
            te_file = explicit_te_file or (
                "" if explicit_te and explicit_te != cached_te else cached_te_file
            )
            dreq = mr.DistillCacheRequest(
                cache=treq.cache,
                text_encoder=te_name,
                te_file=te_file,
                model_dir=treq.model_dir,
            )
            jobs_to_submit.append(("moss-teacher-cache", dreq))
        jobs_to_submit.append(("moss-train", treq))
    if action == "test":
        values = apply_moss_custom_paths(body.get("test") or {})
        jobs_to_submit.append(("moss-test", _coerce_for_cls(mr.GenerateRequest, values)))
    if not jobs_to_submit:
        raise ValueError(f"Unknown MOSS action: {action}")

    submitted = []
    meta = {key: body[key] for key in ("recipe", "preset") if body.get(key)}
    try:
        for label, req in jobs_to_submit:
            result = await asyncio.to_thread(
                gui_daemon.submit_command, label=label,
                argv=[sys.executable, str(ROOT / req.SCRIPT), *req.to_argv()],
                config_snapshot=clean_snapshot({**dataclasses.asdict(req), **meta}),
                **timing,
            )
            submitted.append({"job_id": extract_job_id(result), "label": label})
        return web.json_response({"ok": True, "jobs": submitted})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_i2i_state(request: web.Request) -> web.Response:
    available = moss_plans.list_i2i_tasks()
    task = request.query.get("task") or (available[0] if available else "")
    if task and task not in mr.I2I_CACHE:
        return web.json_response(
            {"ok": False, "error": f"Unknown i2i task: {task}"}, status=404
        )
    if not task:
        return web.json_response({"ok": True, "tasks": [], "task": None, "hardware_preset": get_setting("moss_hardware_preset", presets.MOSS_DEFAULT)})

    cache_cls = mr.I2I_CACHE[task]

    def _build() -> dict:
        seeds = moss_plans.i2i_task_seeds(task)
        saved_all = get_setting(moss_plans.I2I_SETTINGS_KEY, {}) or {}
        saved_task = saved_all.get(task) or {}

        cache_vals = {**dataclasses.asdict(cache_cls()), **seeds["cache"], **(saved_task.get("cache") or {})}
        train_vals = {**dataclasses.asdict(mr.TrainRequest()), **seeds["train"], **(saved_task.get("train") or {})}
        test_vals = {**dataclasses.asdict(mr.GenerateRequest()), **seeds["test"], **(saved_task.get("test") or {})}

        cache_req = _coerce_for_cls(cache_cls, cache_vals)
        staged_n, staged_path = moss_plans.i2i_staged_count(cache_req)
        out_dir = resolve_under_home(cache_vals.get("out") or cache_cls().out)
        counts = ms.cache_counts(out_dir)
        test_out = resolve_under_home(test_vals.get("out_dir") or mr.GenerateRequest().out_dir)

        return {
            "ok": True,
            "tasks": available,
            "task": task,
            "hardware_preset": get_setting("moss_hardware_preset", presets.MOSS_DEFAULT),
            "schemas": {
                "cache": _request_schema(cache_cls, task_filter="i2i"),
                "train": _request_schema(mr.TrainRequest, task_filter="i2i"),
                "test": _request_schema(mr.GenerateRequest, task_filter="i2i"),
            },
            "values": {"cache": cache_vals, "train": train_vals, "test": test_vals},
            "plans": {
                "train": moss_plans.train_plans(seeds["train"]),
                "test": moss_plans.generate_plans(seeds["test"]),
            },
            "staged": {
                "count": staged_n,
                "path": str(staged_path),
            },
            "cache_counts": dataclasses.asdict(counts) if dataclasses.is_dataclass(counts) else {},
            "test_runs": _list_moss_test_runs(test_out),
        }

    return web.json_response(await asyncio.to_thread(_build))


async def handle_i2i_save(request: web.Request) -> web.Response:
    body = await request.json()
    task = body.get("task")
    if not task or task not in mr.I2I_CACHE:
        return web.json_response({"ok": False, "error": "Invalid task"}, status=400)
    saved_all = dict(get_setting(moss_plans.I2I_SETTINGS_KEY, {}) or {})
    task_bucket = dict(saved_all.get(task) or {})
    for part in ("cache", "train", "test"):
        if part in body and isinstance(body[part], dict):
            task_bucket[part] = body[part]
    saved_all[task] = task_bucket
    set_setting(moss_plans.I2I_SETTINGS_KEY, saved_all)
    return web.json_response({"ok": True, "task": task})


async def handle_i2i_run(request: web.Request) -> web.Response:
    body = await request.json()
    try:
        timing = schedule(body)
    except (ValueError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    task = body.get("task")
    action = body.get("action")  # stage | cache | prep_chain | train | test | train_chain
    if not task or task not in mr.I2I_CACHE:
        return web.json_response({"ok": False, "error": "Invalid task"}, status=400)

    cache_cls = mr.I2I_CACHE[task]
    jobs_to_submit: list[tuple[str, list[str], dict[str, str] | None, dict | None]] = []

    if action in ("stage", "prep_chain"):
        sreq = moss_plans.StageRequest()
        jobs_to_submit.append(
            (
                f"moss-i2i-stage:{task}",
                [sys.executable, str(ROOT / sreq.SCRIPT), *sreq.to_argv()],
                {"TASK": task},
                {"task": task},
            )
        )
    if action in ("cache", "prep_chain"):
        creq = _coerce_for_cls(cache_cls, apply_moss_custom_paths(body.get("cache") or {}))
        jobs_to_submit.append(
            (
                f"moss-i2i-cache:{task}",
                [sys.executable, str(ROOT / creq.SCRIPT), *creq.to_argv()],
                None,
                clean_snapshot({**dataclasses.asdict(creq), "task": task}),
            )
        )
    if action in ("train", "train_chain"):
        treq = _coerce_for_cls(mr.TrainRequest, apply_moss_custom_paths(body.get("train") or {}))
        jobs_to_submit.append(
            (
                f"moss-i2i-train:{task}",
                [sys.executable, str(ROOT / treq.SCRIPT), *treq.to_argv()],
                None,
                clean_snapshot({**dataclasses.asdict(treq), "task": task}),
            )
        )
    if action in ("test", "train_chain"):
        greq = _coerce_for_cls(mr.GenerateRequest, apply_moss_custom_paths(body.get("test") or {}))
        jobs_to_submit.append(
            (
                f"moss-i2i-test:{task}",
                [sys.executable, str(ROOT / greq.SCRIPT), *greq.to_argv()],
                None,
                clean_snapshot({**dataclasses.asdict(greq), "task": task}),
            )
        )
    if not jobs_to_submit:
        return web.json_response({"ok": False, "error": f"Unknown action: {action}"}, status=400)

    submitted: list[dict] = []
    try:
        for label, argv, env, snap in jobs_to_submit:
            result = await asyncio.to_thread(
                gui_daemon.submit_command,
                label=label,
                argv=argv,
                extra_env=env,
                config_snapshot=snap,
                **timing,
            )
            submitted.append({"job_id": extract_job_id(result), "label": label})
        return web.json_response({"ok": True, "jobs": submitted})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_t2i_preview(request: web.Request) -> web.Response:
    body = await request.json()
    src_str = str(body.get("source_dir") or mr.CacheRequest().src).strip()
    try:
        resolution = max(256, int(body.get("resolution") or mr.CacheRequest().resolution))
    except (TypeError, ValueError):
        return web.json_response({"ok": False, "error": "resolution must be an integer"}, status=400)
    limit = min(int(body.get("limit") or 24), 60)

    def _build() -> dict:
        src_p = resolve_under_home(src_str)
        if not src_p.is_dir():
            return {"ok": True, "source_dir": src_str, "total_images": 0, "buckets": {}, "items": []}
        originals, skip = ms.original_tree(src_p)
        images, _ = ms.source_pairs(src_p, originals, skip)
        return _build_size_preview(images, src_str, resolution, _moss_target_size, limit=limit)

    return web.json_response(await asyncio.to_thread(_build))


def register(app: web.Application) -> None:
    app.router.add_get("/api/moss/t2i/state", handle_t2i_state)
    app.router.add_post("/api/moss/t2i/save", handle_t2i_save)
    app.router.add_post("/api/moss/t2i/recipe", handle_t2i_recipe)
    app.router.add_post("/api/moss/t2i/preview", handle_t2i_preview)
    app.router.add_post("/api/moss/t2i/run", handle_t2i_run)
    app.router.add_get("/api/moss/i2i/state", handle_i2i_state)
    app.router.add_post("/api/moss/i2i/save", handle_i2i_save)
    app.router.add_post("/api/moss/i2i/run", handle_i2i_run)
