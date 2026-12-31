"""Preprocess routes: knobs, caption step toggles, dataset scan, resize bucket
preview, and daemon job submission (full pipeline or PE-only)."""

from __future__ import annotations

import asyncio
import dataclasses
import json
import logging
import sys
from pathlib import Path

import imagesize
import toml
from aiohttp import web

from gui.core import anime_tools_panel as atp
from gui.core import config_io as cio
from gui.core import discovery as disc
from gui.core import submit as sub
from gui.core.model_paths import apply_anima_paths, custom_model_env
from gui.core.paths import (
    CONFIGS_DIR,
    ROOT,
    get_setting,
    read_gui_settings,
    set_setting,
)
from gui.core.presets import anima_custom
from gui.core.probes import count_preprocess_caches
from gui.jobs import daemon as gui_daemon
from gui.tabs.preprocess import caption_steps as cs
from gui.tabs.preprocess import knobs as K
from gui.tabs.preprocess import stage_form as sf
from gui.web.routes.daemon import extract_job_id
from library.preprocess import resize_preview as rp

_PP_CONFIG_FILE = CONFIGS_DIR / "preprocess.toml"


def _load_pp_cfg() -> dict:
    return toml.load(_PP_CONFIG_FILE) if _PP_CONFIG_FILE.is_file() else {}


def _knob_schema() -> list[dict]:
    items = []
    for k in K.KNOBS:
        items.append(
            {
                "key": k.key,
                "section": getattr(k, "section", "general"),
                "kind": getattr(k, "kind", type(k.default).__name__),
                "default": k.default,
                "env": getattr(k, "env", None),
                "is_caption_step": k.key in cs.CAPTION_STEP_KEYS,
            }
        )
    return items


async def handle_preprocess_state(request: web.Request) -> web.Response:
    variant = request.query.get("variant") or "lora"
    preset = request.query.get("preset") or get_setting("hardware_preset", "")
    pp_cfg = _load_pp_cfg()
    settings = read_gui_settings()
    defaults = K.resolved_defaults(pp_cfg, settings)
    saved_meta = get_setting("preprocess_overrides", {}) or {}
    values = K.load_values(saved_meta, defaults)
    schemas = sf.load_stage_schemas()
    stages = []
    stage_values = {}
    for sid in sf.STAGE_IDS:
        schema = schemas[sid]
        seeded = sf.seeded_defaults(schema, pp_cfg)
        stage_values[sid] = sf.load_stage_values(saved_meta, sid, seeded)
        stages.append({
            "id": sid,
            "fields": sf.visible_fields(schema),
            "defaults": seeded,
            "values": stage_values[sid],
        })

    src_dir_str = str(values.get("source_image_dir") or K.DEFAULT_SOURCE_IMAGE_DIR)
    src_dir = (ROOT / src_dir_str).resolve() if not Path(src_dir_str).is_absolute() else Path(src_dir_str)
    def _scan() -> dict:
        source_imgs = disc._imgs(src_dir) if src_dir.is_dir() else []
        merged = {}
        if cio.variant_path(variant).is_file():
            merged, _ = cio.merged_gui_variant_preset(variant, preset)
        scoped = sub.scoped_paths(merged) if merged else {}
        cdir = sub.cache_dir(scoped) if scoped else cio.default_lora_cache_dir()
        require_pe, pe_encoder = sub.repa_requirements(scoped) if scoped else (False, None)
        caches = count_preprocess_caches(cdir, pe_encoder=pe_encoder)
        stale = atp.export_is_stale(ROOT)
        raw_toml = _PP_CONFIG_FILE.read_text(encoding="utf-8") if _PP_CONFIG_FILE.is_file() else ""
        return {
            "source_image_count": len(source_imgs),
            "cache_dir": str(cdir),
            "cache_counts": caches,
            "require_pe": require_pe,
            "pe_encoder": pe_encoder,
            "anime_tools_export_stale": stale,
            "raw_preprocess_toml": raw_toml,
        }

    scan_out = await asyncio.to_thread(_scan)

    return web.json_response(
        {
            "ok": True,
            "knobs": _knob_schema(),
            "stages": stages,
            "stage_values": stage_values,
            "caption_step_keys": list(cs.CAPTION_STEP_KEYS),
            "defaults": defaults,
            "values": values,
            "source_dir": src_dir_str,
            "crop_anchors": list(rp.RESIZE_CROP_ANCHORS.keys()),
            **scan_out,
        }
    )


async def handle_preprocess_save(request: web.Request) -> web.Response:
    body = await request.json()
    values = body.get("values")
    if not isinstance(values, dict):
        return web.json_response({"ok": False, "error": "values must be dict"}, status=400)
    pp_cfg = _load_pp_cfg()
    settings = read_gui_settings()
    defaults = K.resolved_defaults(pp_cfg, settings)
    saved = settings.get("preprocess_overrides") or {}
    merged_meta = K.merge_into_meta(saved, K.load_values(values, defaults), defaults)
    stages = body.get("stages", {})
    if not isinstance(stages, dict):
        return web.json_response({"ok": False, "error": "stages must be dict"}, status=400)
    if stages:
        schemas = sf.load_stage_schemas()
        seeded = {sid: sf.seeded_defaults(schemas[sid], pp_cfg) for sid in sf.STAGE_IDS}
        sf.merge_stages_into_meta(merged_meta, stages, seeded, include_mask=False)
    set_setting("preprocess_overrides", merged_meta)
    if "source_image_dir" in values:
        set_setting("source_image_dir", values["source_image_dir"])
    return web.json_response({"ok": True, "saved": merged_meta})


async def handle_resize_preview(request: web.Request) -> web.Response:
    body = await request.json()
    src_str = (body.get("source_dir") or K.DEFAULT_SOURCE_IMAGE_DIR).strip()
    target_res = body.get("target_res") or [1024]
    crop_anchor = body.get("crop_anchor") or rp.DEFAULT_RESIZE_CROP_ANCHOR
    crop_margins = body.get("crop_margins")
    max_ratio = float(body.get("max_ratio") or rp.DEFAULT_FREEFIT_MAX_RATIO)
    limit = min(int(body.get("limit") or 24), 60)

    src_dir = (ROOT / src_str).resolve() if not Path(src_str).is_absolute() else Path(src_str)
    def _build_preview() -> dict:
        if not src_dir.is_dir():
            return {"ok": True, "source_dir": src_str, "total_images": 0, "buckets": {}, "items": []}

        imgs = disc._imgs(src_dir)
        bucket_counts: dict[str, int] = {}
        items: list[dict] = []

        for idx, p in enumerate(imgs):
            try:
                w, h = imagesize.get(p)
            except Exception:
                logging.getLogger(__name__).debug("Cannot read image size for %s", p, exc_info=True)
                continue
            if w <= 0 or h <= 0:
                continue
            prev = rp.compute_resize_preview(
                w,
                h,
                target_res,
                crop_anchor=crop_anchor,
                crop_margins=crop_margins,
                max_ratio=max_ratio,
            )
            bw, bh = prev.target_size
            bkey = f"{bw}x{bh}"
            bucket_counts[bkey] = bucket_counts.get(bkey, 0) + 1
            if idx < limit:
                rel = None
                try:
                    rel = p.resolve().relative_to(ROOT.resolve()).as_posix()
                except ValueError:
                    rel = None
                items.append(
                    {
                        "name": p.name,
                        "rel_path": rel,
                        "orig_w": w,
                        "orig_h": h,
                        "target_w": bw,
                        "target_h": bh,
                        "tier": prev.tier,
                        "preview": dataclasses.asdict(prev),
                    }
                )

        return {
            "ok": True,
            "source_dir": src_str,
            "total_images": len(imgs),
            "buckets": dict(sorted(bucket_counts.items(), key=lambda kv: -kv[1])),
            "items": items,
        }

    return web.json_response(await asyncio.to_thread(_build_preview))


async def handle_preprocess_run(request: web.Request) -> web.Response:
    body = await request.json()
    variant = body.get("variant") or "lora"
    preset = body.get("preset") or get_setting("hardware_preset", "")
    values = body.get("values") or {}
    only = (body.get("only") or "").strip()
    skip = (body.get("skip") or "").strip()
    reconcile = body.get("reconcile") is True

    pp_cfg = _load_pp_cfg()
    settings = read_gui_settings()
    defaults = K.resolved_defaults(pp_cfg, settings)
    tab_env = K.to_env(values, defaults) if values else {}
    stages = body.get("stages", {})
    if not isinstance(stages, dict):
        return web.json_response({"ok": False, "error": "stages must be dict"}, status=400)
    if stages:
        tab_env[sf.STAGE_VALUES_ENV] = json.dumps(stages)
    daemon_preset = "default" if preset in anima_custom() else preset
    env = custom_model_env(sub.preprocess_env(variant, daemon_preset, tab_env))

    argv = [sys.executable, str(ROOT / "tasks.py"), "preprocess"]
    if only:
        argv += ["--only", only]
    if skip:
        argv += ["--skip", skip]
    if reconcile:
        argv += ["--reconcile"]
        if body.get("delete") is True:
            argv.append("--delete")

    merged = {}
    if cio.variant_path(variant).is_file():
        merged, _ = cio.merged_gui_variant_preset(variant, preset)
    snap = sub.preprocess_snapshot(merged, K.to_overrides(values) if values else {})

    apply_anima_paths(snap, env)
    label = f"preprocess:{only}" if only else "preprocess"
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label=label,
            argv=argv,
            extra_env=env,
            config_snapshot=snap,
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result), "label": label})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


def register(app: web.Application) -> None:
    app.router.add_get("/api/preprocess/state", handle_preprocess_state)
    app.router.add_post("/api/preprocess/save", handle_preprocess_save)
    app.router.add_post("/api/preprocess/preview", handle_resize_preview)
    app.router.add_post("/api/preprocess/run", handle_preprocess_run)
