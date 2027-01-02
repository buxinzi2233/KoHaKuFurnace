"""Service routes: Models catalog (strictly offline inspection, opt-in download),
Custom Kernels probe, anime_tools panel lifecycle, TensorBoard manager, and
repo-scoped sample/media serving."""

from __future__ import annotations

import asyncio
import importlib.util
import logging
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from aiohttp import web

from gui.core import anime_tools_panel as atp
from gui.core import custom_kernels as ck
from gui.core.model_paths import ModelPaths, disk_info, validated_paths
from gui.core.paths import IMAGE_EXTS, ROOT, set_setting
from gui.core.probes import list_sample_images
from gui.i18n import available_languages, set_language, t
from gui.jobs import daemon as gui_daemon
from gui.web.routes.daemon import extract_job_id
from library import downloads as DL
from library.qwen21 import requests as qwen_req

_TITLE_KEYS: dict[str, str] = {
    "anima_dit": "model_anima_dit",
    "anima_te": "model_anima_te",
    "anima_vae": "model_anima_vae",
    "pe_core": "model_pe",
    "vocab_pack": "model_vocab_pack",
    "sam3": "model_sam3",
    "pe_spatial": "model_pe_spatial",
    "danbooru_tags": "model_danbooru_tags",
    "tagger_backbone": "model_tagger",
}

_PACK_KEYS: dict[str, str] = {
    "anima": "models_pack_anima",
    "anima-dit-int8": "models_pack_anima_dit_int8",
    "anima-pixel-head": "models_pack_anima_pixel_head",
    "anima-vae-sorry": "models_pack_anima_vae_sorry",
    "pe": "models_pack_pe",
    "cjk": "models_pack_cjk",
    "moss-base": "models_pack_moss_base",
    "moss-sft": "models_pack_moss_sft",
    "moss-dit-int8": "models_pack_moss_dit_int8",
    "moss-te-int8": "models_pack_moss_te_int8",
    "moss-te-fp8": "models_pack_moss_te_fp8",
    "moss-te-bf16": "models_pack_moss_te_bf16",
    "tagger": "models_pack_tagger",
    "tags": "models_pack_tags",
    "masking": "models_pack_masking",
    "ocr": "models_pack_ocr",
    "grouping": "models_pack_grouping",
}


class TensorBoardManager:
    """Qt-free subprocess manager for TensorBoard."""

    PORT = 6006

    def __init__(self, host: str = "127.0.0.1") -> None:
        self._host = host
        self._proc: subprocess.Popen | None = None
        self._log_dir: str | None = None

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.poll() is None

    @property
    def log_dir(self) -> str | None:
        return self._log_dir if self.running else None

    def start(self, log_dir: str) -> int:
        if importlib.util.find_spec("tensorboard") is None:
            raise RuntimeError("tensorboard is not installed in the current .venv")
        if self.running:
            if self._log_dir == log_dir:
                return self.PORT
            self.stop()
        self._proc = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "tensorboard.main",
                f"--logdir={log_dir}",
                f"--port={self.PORT}",
                "--bind_all" if self._host in ("0.0.0.0", "::") else f"--host={self._host}",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        self._log_dir = log_dir
        return self.PORT

    def stop(self) -> None:
        if self._proc is not None:
            try:
                self._proc.terminate()
                self._proc.wait(timeout=3)
            except Exception:
                logging.getLogger(__name__).debug("TensorBoard stop failed", exc_info=True)
            self._proc = None
        self._log_dir = None


def _list_tb_runs() -> list[dict]:
    logs_root = ROOT / "logs"
    if not logs_root.is_dir():
        return []
    runs: list[dict] = []
    for ev in logs_root.rglob("events.out.tfevents.*"):
        rdir = ev.parent
        rel = rdir.relative_to(logs_root).as_posix()
        if any(r["name"] == rel for r in runs):
            continue
        runs.append(
            {
                "name": rel,
                "path": rdir.relative_to(ROOT).as_posix(),
                "mtime": rdir.stat().st_mtime,
            }
        )
    runs.sort(key=lambda r: r["mtime"], reverse=True)
    return runs[:60]


def _hf_auth() -> dict:
    if any(os.environ.get(k, "").strip() for k in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN")):
        return {"authenticated": True, "source": "env"}
    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache" / "huggingface")
    try:
        if (home / "token").read_bytes().strip():
            return {"authenticated": True, "source": "token_file"}
    except OSError:
        pass
    return {"authenticated": False, "source": "none"}


def _asset_bytes(asset: DL.Asset) -> int:
    names = (*asset.files, *asset.optional)
    if asset.dest is None:
        from huggingface_hub import try_to_load_from_cache

        paths = set()
        for name in names:
            remote = f"{asset.subfolder}/{name}" if asset.subfolder else name
            hit = try_to_load_from_cache(
                asset.repo, remote, revision=asset.revision or None, repo_type=asset.repo_type
            )
            if isinstance(hit, str):
                paths.add(Path(hit))
    elif asset.derived:
        paths = {asset.dest / name for name in asset.derived}
    else:
        paths = {asset.dest / Path(name).name for name in names}
    total = 0
    for path in paths:
        try:
            total += path.stat().st_size
        except OSError:
            continue  # Optional files may be absent.
    return total


async def handle_models(request: web.Request) -> web.Response:
    """Strictly offline catalog inspection — NEVER triggers downloads."""
    lang = request.query.get("lang")
    if lang and lang in available_languages():
        set_language(lang)

    def _inspect() -> dict:
        models = ModelPaths()
        assets = DL.full_catalog()
        by_pack: dict[str, list[dict]] = {}
        for a in assets:
            title_key = _TITLE_KEYS.get(a.id)
            dest = models.resolve(a)
            installed = dest.installed
            size = 0
            if installed:
                size = dest.direct.stat().st_size if dest.direct else _asset_bytes(dest.asset)
            row = {
                "id": a.id,
                "pack": a.pack,
                "title": t(title_key) if title_key else a.title,
                "repo": a.repo,
                "location": str(dest.direct or dest.asset.location),
                "default_location": str(a.location),
                "custom_path": dest.custom_path,
                "is_custom": dest.is_custom,
                "installed": installed,
                "size_bytes": size,
                "gated_note": str(getattr(a, "gated", "") or ""),
                "gated": bool(getattr(a, "gated", False)),
                "optional": bool(getattr(a, "optional", False)),
                "used_by": getattr(a, "used_by", "") or "",
                "notes": getattr(a, "notes", "") or "",
                "cli": f"make download-model ARGS={a.id}",
            }
            by_pack.setdefault(a.pack, []).append(row)

        packs_out = []
        for p in DL.PACKS:
            pk = _PACK_KEYS.get(p.id)
            rows = by_pack.get(p.id, [])
            missing = [r["id"] for r in rows if not r["installed"]]
            packs_out.append(
                {
                    "id": p.id,
                    "title": t(pk) if pk else p.title,
                    "description": t(f"{pk}_desc") if pk else p.description,
                    "cli": f"make download-model ARGS={p.id}",
                    "installed_count": sum(1 for r in rows if r["installed"]),
                    "total_count": len(rows),
                    "missing_ids": missing,
                    "missing_cli": f'make download-model ARGS="{" ".join(missing)}"' if missing else "",
                    "has_gated": any(r["gated"] for r in rows),
                    "installed_bytes": sum(r["size_bytes"] for r in rows),
                    "assets": rows,
                }
            )
        directory = models.directory
        qwen_dir = qwen_req.resolve_model_dir(None)
        return {
            "ok": True,
            "models_root": models.root,
            "effective_models_dir": str(directory),
            "default_models_dir": str(models.default),
            "symlink_status": models.link_status(),
            "models_dir": str(directory),
            "models_dir_exists": directory.is_dir(),
            "disk": disk_info(directory),
            "hf_auth": _hf_auth(),
            "packs": packs_out,
            "qwen_model": {
                "dir": str(qwen_dir),
                "env_var": qwen_req.MODEL_DIR_ENV,
                "installed": (qwen_dir / "model_index.json").is_file(),
            },
        }

    return web.json_response(await asyncio.to_thread(_inspect))


async def handle_model_paths(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict) or not body or body.keys() - {"models_root", "asset_paths"}:
        return web.json_response({"ok": False, "error": "Expected models_root or asset_paths"}, status=400)
    try:
        for key, value in validated_paths(body).items():
            set_setting(key, value)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    return await handle_models(request)


async def handle_model_symlink(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict) or body.get("confirm") is not True or not isinstance(body.get("unlink", False), bool):
        return web.json_response({"ok": False, "error": "Expected confirm=true and optional boolean unlink"}, status=400)
    try:
        await asyncio.to_thread(ModelPaths().change_link, body.get("unlink", False))
    except (OSError, ValueError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=409)
    return await handle_models(request)


def _download_targets(names: list[str], missing_only: bool, models: ModelPaths) -> list[str]:
    assets = DL.by_id()
    packs = DL.by_pack(tuple(assets.values()))
    targets = []
    for name in names:
        if name not in packs and name not in assets:
            raise ValueError(f"Unknown model or pack: {name}")
        if missing_only:
            # A CLI alias like "pe" may select more than the displayed pack.
            rows = packs[name] if name in packs else (assets[name],)
            targets.extend(a.id for a in rows if not models.resolve(a).installed)
        else:
            targets.append(name)
    return list(dict.fromkeys(targets))


async def handle_models_download(request: web.Request) -> web.Response:
    """Opt-in manual model download — requires explicit confirm=true."""
    body = await request.json()
    if not isinstance(body, dict) or body.get("confirm") is not True:
        return web.json_response(
            {"ok": False, "error": "Explicit confirm=true is required to download models"},
            status=400,
        )
    targets = body.get("targets", [])
    missing_only = body.get("missing_only", False)
    if not isinstance(targets, list) or not isinstance(missing_only, bool):
        return web.json_response({"ok": False, "error": "Invalid targets or missing_only"}, status=400)
    if "target" in body:
        targets = [body["target"], *targets]
    if not targets or not all(isinstance(t, str) and t.strip() for t in targets):
        return web.json_response({"ok": False, "error": "A target is required"}, status=400)
    names = [t.strip() for t in targets]
    try:
        models = ModelPaths()
        selected = await asyncio.to_thread(_download_targets, names, missing_only, models)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not selected:
        return web.json_response({"ok": True, "already_installed": True, "job_id": None, "targets": []})
    argv = [sys.executable, str(ROOT / "tasks.py"), "download-model", *selected]
    if models.root or models.overrides:
        argv = [sys.executable, "-m", "gui.core.model_paths", "--download", *selected]
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label=f"download-model:{','.join(names)}",
            argv=argv,
            extra_env={},
        )
        return web.json_response(
            {"ok": True, "job_id": extract_job_id(result), "target": names[0], "targets": selected}
        )
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_kernels(_request: web.Request) -> web.Response:
    def _probe() -> dict:
        status = ck.probe()
        items = [k for k in (status.fa2, status.kitchen) if k is not None]
        return {
            "ok": True,
            "has_torch": importlib.util.find_spec("torch") is not None,
            "platform_tag": status.platform_tag,
            "saved_stack": status.saved_stack,
            "recommended_stack": status.recommended_stack,
            "gpu_major": status.gpu_major,
            "fa2_available": status.fa2_available,
            "all_current": status.all_current,
            "kernels": [
                {
                    "name": k.dist,
                    "dist": k.dist,
                    "installed": k.installed,
                    "expected": k.expected,
                    "custom": k.custom,
                    "current": k.current,
                }
                for k in items
            ],
        }

    return web.json_response(await asyncio.to_thread(_probe))


async def handle_kernels_install(request: web.Request) -> web.Response:
    body = await request.json()
    if not body.get("confirm"):
        return web.json_response(
            {"ok": False, "error": "Explicit confirm=true is required"}, status=400
        )
    stack = (body.get("stack") or "").strip()
    env = {"ANIMA_TORCH": stack} if stack else None
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label=f"sync:{stack or 'default'}",
            argv=[sys.executable, str(ROOT / "tasks.py"), "sync"],
            extra_env=env,
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result)})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_anime_tools_status(_request: web.Request) -> web.Response:
    def _check() -> dict:
        running_url = atp.find_running(ROOT)
        stale = atp.export_is_stale(ROOT)
        return {
            "ok": True,
            "running": bool(running_url),
            "url": running_url,
            "export_stale": stale,
            "settings_path": str(atp.settings_path(ROOT)),
        }

    return web.json_response(await asyncio.to_thread(_check))


async def handle_anime_tools_start(request: web.Request) -> web.Response:
    body = await request.json() if request.can_read_body else {}
    src_dir = body.get("source_image_dir")

    def _start() -> dict:
        seed_warnings: list[str] = []
        if src_dir:
            res = atp.seed_settings(src_dir)
            seed_warnings = list(getattr(res, "warnings", []) or [])
        url = atp.find_running(ROOT)
        if not url:
            log = atp.log_path(ROOT)
            offset = log.stat().st_size if log.is_file() else 0
            atp.launch(ROOT)
            deadline = time.monotonic() + 8
            while time.monotonic() < deadline:
                url = atp.url_in_log(log, offset) or atp.find_running(ROOT)
                if url:
                    break
                time.sleep(0.25)
        return {
            "ok": True,
            "running": bool(url),
            "url": url,
            "warnings": seed_warnings,
            "export_stale": atp.export_is_stale(ROOT),
        }

    return web.json_response(await asyncio.to_thread(_start))


def _tb(request: web.Request) -> TensorBoardManager:
    from gui.web.app import TB_MANAGER_KEY

    return request.app[TB_MANAGER_KEY]


async def handle_tb_status(request: web.Request) -> web.Response:
    tb = _tb(request)
    runs = await asyncio.to_thread(_list_tb_runs)
    return web.json_response(
        {
            "ok": True,
            "installed": importlib.util.find_spec("tensorboard") is not None,
            "running": tb.running,
            "port": tb.PORT,
            "url": f"http://127.0.0.1:{tb.PORT}" if tb.running else None,
            "log_dir": tb.log_dir,
            "runs": runs,
        }
    )


async def handle_tb_start(request: web.Request) -> web.Response:
    tb = _tb(request)
    body = await request.json() if request.can_read_body else {}
    log_dir_rel = (body.get("log_dir") or "logs").strip()
    target = (ROOT / log_dir_rel).resolve()
    try:
        target.relative_to(ROOT.resolve())
    except ValueError:
        return web.json_response({"ok": False, "error": "log_dir outside repo"}, status=400)
    try:
        port = tb.start(str(target))
        return web.json_response(
            {"ok": True, "running": True, "port": port, "url": f"http://127.0.0.1:{port}"}
        )
    except RuntimeError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def handle_tb_stop(request: web.Request) -> web.Response:
    tb = _tb(request)
    tb.stop()
    return web.json_response({"ok": True, "running": False})


async def handle_tb_delete_run(request: web.Request) -> web.Response:
    name = request.match_info["name"]
    logs_root = (ROOT / "logs").resolve()
    target = (logs_root / name).resolve()
    try:
        target.relative_to(logs_root)
    except ValueError:
        return web.json_response({"ok": False, "error": "invalid run path"}, status=400)
    if target == logs_root or not target.is_dir():
        return web.json_response({"ok": False, "error": "run not found"}, status=404)
    shutil.rmtree(target)
    return web.json_response({"ok": True, "deleted": name})


async def handle_samples(request: web.Request) -> web.Response:
    job_id = request.query.get("job_id", "")
    try:
        limit = max(0, min(int(request.query.get("limit") or 48), 200))
    except ValueError:
        return web.json_response({"ok": False, "error": "Invalid limit"}, status=400)
    if job_id and not re.fullmatch(r"[\w-]+", job_id):
        return web.json_response({"ok": False, "error": "Invalid job ID"}, status=400)
    result = await asyncio.to_thread(list_sample_images, limit, job_id, request.query.get("folder", ""))
    return web.json_response({"ok": True, **result})


async def handle_media(request: web.Request) -> web.StreamResponse:
    """Safe repo-scoped static image serving for samples and previews."""
    rel = (request.query.get("path") or "").strip().lstrip("/")
    if not rel:
        return web.json_response({"ok": False, "error": "path required"}, status=400)
    candidate = (ROOT / rel).resolve()
    try:
        candidate.relative_to(ROOT.resolve())
    except ValueError:
        return web.json_response({"ok": False, "error": "forbidden"}, status=403)
    if not candidate.is_file() or candidate.suffix.lower() not in IMAGE_EXTS:
        return web.json_response({"ok": False, "error": "not found"}, status=404)
    return web.FileResponse(candidate, headers={"Cache-Control": "private, max-age=60"})


def register(app: web.Application) -> None:
    app.router.add_get("/api/models", handle_models)
    app.router.add_post("/api/models/paths", handle_model_paths)
    app.router.add_post("/api/models/symlink", handle_model_symlink)
    app.router.add_post("/api/models/download", handle_models_download)
    app.router.add_get("/api/kernels", handle_kernels)
    app.router.add_post("/api/kernels/install", handle_kernels_install)
    app.router.add_get("/api/anime-tools/status", handle_anime_tools_status)
    app.router.add_post("/api/anime-tools/start", handle_anime_tools_start)
    app.router.add_get("/api/tensorboard/status", handle_tb_status)
    app.router.add_post("/api/tensorboard/start", handle_tb_start)
    app.router.add_post("/api/tensorboard/stop", handle_tb_stop)
    app.router.add_delete("/api/tensorboard/runs/{name:.+}", handle_tb_delete_run)
    app.router.add_get("/api/samples", handle_samples)
    app.router.add_get("/api/media", handle_media)
