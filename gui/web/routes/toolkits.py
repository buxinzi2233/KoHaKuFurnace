"""Toolkit routes: Merge (to DiT / merge LoRAs / extract delta), Turbo Distill
sectioned TOML, and Soup pipeline."""

from __future__ import annotations

import asyncio
import shlex
import sys
from pathlib import Path

import tomlkit
from aiohttp import web
from tomlkit.items import Table

from gui.core import discovery as disc
from gui.core.model_paths import custom_model_env
from gui.core.paths import ROOT
from gui.core.probes import scan_adapter
from gui.jobs import daemon as gui_daemon
from gui.web.routes.daemon import extract_job_id
from library.env import resolve_under_home

_DEFAULT_DIT = "models/diffusion_models/anima-base-v1.0.safetensors"
_SECTIONED_CONFIGS = {
    "turbo": ROOT / "configs" / "methods" / "turbo.toml",
    "soup": ROOT / "configs" / "soup" / "soup.toml",
}


def _safe_under_root(path_str: str) -> Path:
    p = Path(path_str)
    full = p.resolve() if p.is_absolute() else (ROOT / p).resolve()
    full.relative_to(ROOT.resolve())
    return full


def _parse_sectioned_toml(path: Path) -> dict:
    text = path.read_text(encoding="utf-8")
    doc = tomlkit.parse(text)
    sections: list[dict] = []
    root_fields: list[dict] = []

    def _extract_comment(item) -> str:
        trivia = getattr(item, "trivia", None)
        if trivia and getattr(trivia, "comment", ""):
            return str(trivia.comment).lstrip("# ").strip()
        return ""

    for key, val in doc.items():
        if isinstance(val, Table):
            fields = []
            for sk, sv in val.items():
                fields.append(
                    {
                        "key": sk,
                        "value": sv.unwrap() if hasattr(sv, "unwrap") else sv,
                        "comment": _extract_comment(sv),
                    }
                )
            sections.append({"name": key, "fields": fields})
        else:
            root_fields.append(
                {
                    "key": key,
                    "value": val.unwrap() if hasattr(val, "unwrap") else val,
                    "comment": _extract_comment(val),
                }
            )
    if root_fields:
        sections.insert(0, {"name": "", "fields": root_fields})
    return {
        "path": path.relative_to(ROOT).as_posix(),
        "sections": sections,
        "raw_toml": text,
    }


async def handle_merge_scan(_request: web.Request) -> web.Response:
    def _scan() -> dict:
        adapters = [p.relative_to(ROOT).as_posix() for p in disc._adapter_dirs()]
        safetensors = [
            p.relative_to(ROOT).as_posix()
            for p in disc._safetensors_in(ROOT / "output")
            + disc._safetensors_in(ROOT / "models" / "diffusion_models")
        ]
        dit_exists = (ROOT / _DEFAULT_DIT).is_file()
        return {
            "ok": True,
            "default_dit": _DEFAULT_DIT,
            "default_dit_exists": dit_exists,
            "adapter_dirs": adapters,
            "safetensors": sorted(set(safetensors)),
        }

    return web.json_response(await asyncio.to_thread(_scan))


async def handle_merge_inspect(request: web.Request) -> web.Response:
    body = await request.json()
    path_str = (body.get("path") or "").strip()
    if not path_str:
        return web.json_response({"ok": False, "error": "path required"}, status=400)
    try:
        target = _safe_under_root(path_str)
    except ValueError:
        return web.json_response({"ok": False, "error": "path outside repo"}, status=400)
    if target.is_dir():
        cands = sorted(target.glob("*.safetensors"))
        if not cands:
            return web.json_response(
                {"ok": False, "error": "No .safetensors files in directory"}, status=404
            )
        target = cands[-1]
    if not target.is_file():
        return web.json_response({"ok": False, "error": f"File not found: {path_str}"}, status=404)
    info = scan_adapter(target)
    return web.json_response(
        {"ok": True, "path": target.relative_to(ROOT).as_posix(), **info}
    )


async def handle_merge_run(request: web.Request) -> web.Response:
    body = await request.json()
    mode = body.get("mode")
    if mode == "to_dit":
        adapter = (body.get("adapter") or "").strip()
        dit = (body.get("dit") or custom_model_env().get("ANIMA_DIT") or _DEFAULT_DIT).strip()
        output = (body.get("output") or "").strip()
        multiplier = str(body.get("multiplier", 1.0))
        allow_partial = bool(body.get("allow_partial", False))
        if not adapter or not output:
            return web.json_response(
                {"ok": False, "error": "adapter and output are required"}, status=400
            )
        is_file = adapter.lower().endswith(".safetensors") or resolve_under_home(adapter).is_file()
        argv = [
            sys.executable,
            str(ROOT / "scripts" / "toolkits" / "merge_to_dit.py"),
            "--dit",
            dit,
            "--adapter" if is_file else "--adapter_dir",
            adapter,
            "--out",
            output,
            "--multiplier",
            multiplier,
        ]
        if body.get("dtype"):
            argv += ["--dtype", body["dtype"]]
        if allow_partial:
            argv.append("--allow-partial")
        label = "merge:to-dit"
    elif mode == "merge_loras":
        inputs = [item for item in body.get("inputs") or [] if (item.get("path") or "").strip()]
        output = (body.get("output") or "").strip()
        if len(inputs) < 2 or not output:
            return web.json_response(
                {"ok": False, "error": "At least 2 inputs and output are required"},
                status=400,
            )
        argv = [
            sys.executable,
            str(ROOT / "scripts" / "toolkits" / "merge_loras.py"),
            *(item["path"].strip() for item in inputs),
            "--out",
            output,
        ]
        weights = [item.get("weight") for item in inputs]
        if any(w not in (None, "") for w in weights):
            argv += ["--weights", ",".join(str(w) if w not in (None, "") else "1.0" for w in weights)]
        for key in ("dtype", "normalize", "adaln"):
            if body.get(key):
                argv += [f"--{key}", body[key]]
        if body.get("analyze"):
            argv.append("--analyze")
        label = "merge:loras"
    elif mode == "extract_delta":
        base_dit = (body.get("base_dit") or custom_model_env().get("ANIMA_DIT") or _DEFAULT_DIT).strip()
        tuned_dit = (body.get("tuned_dit") or "").strip()
        output = (body.get("output") or "").strip()
        rank = str(body.get("rank", 32))
        if not tuned_dit or not output:
            return web.json_response(
                {"ok": False, "error": "tuned_dit and output are required"}, status=400
            )
        argv = [
            sys.executable,
            str(ROOT / "scripts" / "toolkits" / "extract_delta_lora.py"),
            "--base",
            base_dit,
            "--tuned",
            tuned_dit,
            "--out",
            output,
            "--rank",
            rank,
        ]
        for key in ("include_adaln", "include_final"):
            if body.get(key):
                argv.append(f"--{key}")
        if body.get("save_dtype"):
            argv += ["--save_dtype", body["save_dtype"]]
        label = "merge:extract-delta"
    else:
        return web.json_response({"ok": False, "error": f"Unknown mode: {mode}"}, status=400)

    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command, label=label, argv=argv, extra_env=custom_model_env()
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result), "label": label})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_get_sectioned(request: web.Request) -> web.Response:
    kind = request.match_info["kind"]
    path = _SECTIONED_CONFIGS.get(kind)
    if path is None or not path.is_file():
        return web.json_response({"ok": False, "error": f"Unknown config: {kind}"}, status=404)
    return web.json_response({"ok": True, "kind": kind, **_parse_sectioned_toml(path)})


async def handle_save_sectioned(request: web.Request) -> web.Response:
    kind = request.match_info["kind"]
    path = _SECTIONED_CONFIGS.get(kind)
    if path is None or not path.is_file():
        return web.json_response({"ok": False, "error": f"Unknown config: {kind}"}, status=404)
    body = await request.json()
    if "raw_toml" in body and isinstance(body["raw_toml"], str):
        try:
            tomlkit.parse(body["raw_toml"])
        except Exception as exc:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"TOML error: {exc}"}, status=400)
        path.write_text(body["raw_toml"], encoding="utf-8")
    elif "sections" in body and isinstance(body["sections"], list):
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        for sec in body["sections"]:
            sname = sec.get("name", "")
            target = doc if not sname else doc.setdefault(sname, tomlkit.table())
            for fld in sec.get("fields", []):
                target[fld["key"]] = fld["value"]
        path.write_text(tomlkit.dumps(doc), encoding="utf-8")
    else:
        return web.json_response({"ok": False, "error": "Provide sections or raw_toml"}, status=400)
    return web.json_response({"ok": True, "kind": kind, **_parse_sectioned_toml(path)})


async def handle_turbo_run(_request: web.Request) -> web.Response:
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label="turbo",
            extra_env=custom_model_env(),
            argv=[sys.executable, str(ROOT / "tasks.py"), "turbo"],
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result)})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_soup_run(request: web.Request) -> web.Response:
    body = await request.json()
    pattern = (body.get("path_pattern") or "").strip()
    if not pattern:
        return web.json_response(
            {"ok": False, "error": "path_pattern is required"}, status=400
        )
    argv = [sys.executable, "-m", "scripts.soup.pipeline", "--path_pattern", pattern]
    name = (body.get("name") or "").strip()
    if name:
        argv += ["--name", name]
    for key in ("no_uncond", "resume", "dry_run"):
        if body.get(key):
            argv.append(f"--{key}")
    ft_args = (body.get("ft_args") or "").strip()
    if ft_args:
        try:
            argv += shlex.split(ft_args)
        except ValueError as exc:
            return web.json_response({"ok": False, "error": str(exc)}, status=400)
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command, label="soup", argv=argv, extra_env=custom_model_env()
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result)})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


def register(app: web.Application) -> None:
    app.router.add_get("/api/toolkits/merge/scan", handle_merge_scan)
    app.router.add_post("/api/toolkits/merge/inspect", handle_merge_inspect)
    app.router.add_post("/api/toolkits/merge/run", handle_merge_run)
    app.router.add_get("/api/toolkits/sectioned/{kind}", handle_get_sectioned)
    app.router.add_post("/api/toolkits/sectioned/{kind}/save", handle_save_sectioned)
    app.router.add_post("/api/toolkits/turbo/run", handle_turbo_run)
    app.router.add_post("/api/toolkits/soup/run", handle_soup_run)
