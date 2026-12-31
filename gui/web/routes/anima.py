"""Anima line routes: GUI variants, hardware presets, TOML merge/save/lint,
preflight checkpoint & cache probes, and training submission."""

from __future__ import annotations

import asyncio
import copy
import dataclasses
import datetime
import re
import sys
from pathlib import Path

import toml
import tomlkit
from aiohttp import web
from tomlkit.exceptions import TOMLKitError

from gui.core import config_io as cio
from gui.core import presets
from gui.core import submit as sub
from gui.core import variant_form as vf
from gui.core.model_paths import apply_anima_paths, custom_model_env
from gui.core.paths import CUSTOM_VARIANTS_DIR, ROOT, get_setting, set_setting
from gui.core.probes import (
    count_preprocess_caches,
    find_resumable_checkpoint,
    wipe_resumable_checkpoint,
)
from gui.jobs import daemon as gui_daemon
from gui.web.routes._line_helpers import coerce_for_cls, list_test_runs, request_schema
from gui.web.routes.daemon import extract_job_id, schedule
from gui.web.routes.toolkits import _parse_sectioned_toml
from library.env import resolve_under_home
from library.inference.request import GenerationRequest
from library.lines.requests import request_field as _f

_SAFE_NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_SAFE_VARIANT_RE = re.compile(r"^(?:custom/)?[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")


def _validated_variant_path(variant: str, *, custom_only: bool = False) -> Path:
    if not isinstance(variant, str) or not _SAFE_VARIANT_RE.fullmatch(variant):
        raise ValueError(f"Invalid variant name: {variant!r}")
    if custom_only:
        if not cio.is_custom_variant(variant):
            raise ValueError("Built-in variants cannot be deleted")
        base = CUSTOM_VARIANTS_DIR.resolve()
        target = cio.custom_variant_path(variant).resolve()
    else:
        base = cio.GUI_METHODS_DIR.resolve()
        target = cio.variant_path(variant).resolve()
    if not target.is_relative_to(base):
        raise ValueError(f"Variant path escapes allowed directory: {variant!r}")
    return target


_RECIPES = [
    {"id": name, "base_variant": base, "group": "lora", "overrides": overrides}
    for name, base, overrides in (
        ("lora_standard", "lora", {}),
        ("lora_repa_adaln", "lora", {"use_repa": True, "train_adaln": True}),
        ("lora_sigma_lowres", "lora", {"sigma_lowres": True}),
        ("tlora", "tlora", {}),
        ("hydralora_global", "hydralora", {"use_moe_style": "shared_A", "route_per_layer": False}),
        ("hydralora_per_layer", "hydralora", {"use_moe_style": "shared_A", "route_per_layer": True}),
    )
]

# Accept short Queue Center IDs without duplicating the published recipe definitions.
_PIPELINE_RECIPE_ALIASES = {
    "hydra_moe": "hydralora_per_layer",
    "hydra_global": "hydralora_global",
    "lora_repa": "lora_repa_adaln",
    "tlora_standard": "tlora",
}


def _preset_payload(name: str, section: dict) -> dict:
    meta = section.get("gui") or {}
    return {
        "name": name,
        "label": meta.get("label") or name,
        "description": meta.get("description") or "",
        "vram": meta.get("vram") or "",
    }


def _task_paths() -> dict[str, Path]:
    folder = ROOT / "configs" / "easycontrol"
    return {
        path.stem: path
        for path in sorted(folder.glob("*.toml"))
        if path.stem != "easycontrol" and path.is_file() and path.resolve().parent == folder
    }


def _all_variants_payload() -> dict:
    families: dict[str, list[dict]] = {}
    for fam in ("lora", "tlora", "hydralora", "easycontrol", "experimental"):
        names = cio.list_gui_variants(fam)
        entries = []
        for name in names:
            meta = cio.variant_metadata(name)
            entries.append(
                {
                    "name": name,
                    "family": meta.get("family", fam),
                    "label": meta.get("label") or name,
                    "order": meta.get("order", 999),
                    "is_custom": cio.is_custom_variant(name),
                    "path": cio.variant_path(name).relative_to(ROOT).as_posix(),
                }
            )
        families[fam] = entries
    return families


def _variant_config_payload(variant: str, preset: str) -> dict:
    merged, origins = cio.merged_gui_variant_preset(variant, preset)
    basic_groups, adv_groups = vf.group_fields(
        {k: v for k, v in merged.items() if k not in cio._SKIP}
    )
    vpath = cio.variant_path(variant)
    raw_toml = vpath.read_text(encoding="utf-8") if vpath.is_file() else ""
    lint_raw = cio.lint_variant_configs(variant)
    lint_issues = [
        {
            "source": str(getattr(item, "source", item[0] if isinstance(item, tuple) else "")),
            "key": str(getattr(item, "key", item[1] if isinstance(item, tuple) and len(item) > 1 else "")),
            "message": str(item),
        }
        for item in lint_raw
    ]
    return {
        "variant": variant,
        "preset": preset,
        "is_custom": cio.is_custom_variant(variant),
        "path": vpath.relative_to(ROOT).as_posix(),
        "metadata": cio.variant_metadata(variant),
        "merged": merged,
        "origins": origins,
        "basic_groups": basic_groups,
        "advanced_groups": adv_groups,
        "field_order": vf.FIELD_ORDER,
        "group_order": list(cio._GROUPS.keys()) + ["Other"],
        "basic_keys": sorted(cio._BASIC),
        "raw_toml": raw_toml,
        "lint_issues": lint_issues,
    }


def _variants_payload() -> dict:
    custom = presets.anima_custom()
    hw = [_preset_payload(name, {"gui": meta}) for name, meta in cio.list_hardware_presets()]
    hw.extend(_preset_payload(name, {"gui": row}) for name, row in custom.items())
    hardware_names = {preset["name"] for preset in hw}
    saved_preset = get_setting("hardware_preset", "")
    if not saved_preset and hw:
        saved_preset = hw[0]["name"]
    return {
        "ok": True,
        "families": _all_variants_payload(),
        "hardware_presets": hw,
        "all_presets": [*cio.list_presets(), *custom],
        "all_preset_details": [
            {**_preset_payload(name, section), "is_gui_preset": name in hardware_names}
            for name, section in {**cio._load_all_presets(), **{k: {"gui": v} for k, v in custom.items()}}.items()
        ],
        "active_preset": saved_preset,
        "recipes": _RECIPES,
        "easycontrol_tasks": [
            {"name": name, "path": path.relative_to(ROOT).as_posix()}
            for name, path in _task_paths().items()
        ],
    }


async def handle_list_variants(_request: web.Request) -> web.Response:
    return web.json_response(await asyncio.to_thread(_variants_payload))


def _save_task(path: Path, body: dict) -> None:
    if not isinstance(body, dict):
        raise TypeError("Expected a JSON object")
    if isinstance(body.get("raw_toml"), str):
        text = body["raw_toml"]
    elif isinstance(body.get("sections"), list):
        doc = tomlkit.parse(path.read_text(encoding="utf-8"))
        for section in body["sections"]:
            name = section["name"]
            table = doc if not name else doc.setdefault(name, tomlkit.table())
            for field in section["fields"]:
                key, value = field["key"], field["value"]
                # Preserve comments and formatting on unchanged dataset arrays.
                if key not in table or table[key] != value:
                    table[key] = value
        text = tomlkit.dumps(doc)
    else:
        raise TypeError("Provide sections or raw_toml")
    tomlkit.parse(text)
    path.write_text(text, encoding="utf-8")


async def handle_task_config(request: web.Request) -> web.Response:
    task = request.match_info["task"]
    path = (await asyncio.to_thread(_task_paths)).get(task)
    if path is None:
        return web.json_response({"ok": False, "error": "Unknown EasyControl task"}, status=404)
    try:
        if request.method == "POST":
            await asyncio.to_thread(_save_task, path, await request.json())
        config = await asyncio.to_thread(_parse_sectioned_toml, path)
    except (TOMLKitError, ValueError, KeyError, TypeError) as exc:
        return web.json_response({"ok": False, "error": f"TOML error: {exc}"}, status=400)
    return web.json_response({"ok": True, "task": task, **config})


async def handle_task_train(request: web.Request) -> web.Response:
    task = request.match_info["task"]
    if task not in await asyncio.to_thread(_task_paths):
        return web.json_response({"ok": False, "error": "Unknown EasyControl task"}, status=404)
    try:
        # Already in the daemon queue. Do not enqueue another job and wait on it.
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label=f"easycontrol:{task}",
            argv=[sys.executable, str(ROOT / "tasks.py"), "easycontrol", "--inline"],
            extra_env=custom_model_env({"EASYADAPTER": task}),
        )
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)
    return web.json_response({"ok": True, "job_id": extract_job_id(result), "task": task})


async def handle_get_config(request: web.Request) -> web.Response:
    variant = request.match_info["variant"]
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response(
            {"ok": False, "error": f"Unknown variant: {variant}"}, status=404
        )
    preset = request.query.get("preset") or get_setting("hardware_preset", "")
    if not preset:
        hw = cio.list_hardware_presets()
        preset = hw[0][0] if hw else ""
    return web.json_response({"ok": True, **_variant_config_payload(variant, preset)})


async def handle_save_config(request: web.Request) -> web.Response:
    variant = request.match_info["variant"]
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response(
            {"ok": False, "error": f"Unknown variant: {variant}"}, status=404
        )
    body = await request.json()
    preset = body.get("preset") or get_setting("hardware_preset", "")
    values = body.get("values")
    extra_args_text = body.get("extra_args") or ""

    if not isinstance(values, dict):
        return web.json_response(
            {"ok": False, "error": "values must be a dict"}, status=400
        )

    try:
        extras = vf.parse_extra_args(extra_args_text) if extra_args_text.strip() else None
    except vf.ExtraArgsError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)

    for key in cio._SKIP:
        values.pop(key, None)
        if extras:
            extras.pop(key, None)

    method_orig = cio._load(vpath)
    # Match the virtual sample defaults in merged_gui_variant_preset.
    base = {
        "sample_prompts": [],
        "sample_every_n_epochs": 0,
        "sample_at_first": False,
        "sample_decode_inline": "false",
        **cio._load_base(),
    }
    # Avoid writing a dataset override for an unchanged, inherited "off".
    if (
        values.get("use_valid") is False
        and not cio._base_validation_enabled(base)
        and cio._variant_validation_override(method_orig) is None
    ):
        values.pop("use_valid")
    elif values.get("validation_split_num") in (0, "0"):
        values["use_valid"] = False
    all_presets = cio._load_all_presets()
    all_presets.update({k: row["values"] for k, row in presets.anima_custom().items()})
    preset_overlay = (
        copy.deepcopy(all_presets.get(preset, {})) if preset else {}
    )

    def _read(k: str, default):
        return values.get(k, default)

    new_doc = vf.variant_from_form(
        method_orig,
        values.keys(),
        _read,
        base=base,
        preset_overlay=preset_overlay,
        extras=extras,
    )
    cio._save(vpath, new_doc)
    return web.json_response({"ok": True, **_variant_config_payload(variant, preset)})


async def handle_save_raw_toml(request: web.Request) -> web.Response:
    variant = request.match_info["variant"]
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response(
            {"ok": False, "error": f"Unknown variant: {variant}"}, status=404
        )
    body = await request.json()
    raw = body.get("raw_toml")
    preset = body.get("preset") or get_setting("hardware_preset", "")
    if not isinstance(raw, str):
        return web.json_response(
            {"ok": False, "error": "raw_toml must be a string"}, status=400
        )
    try:
        parsed = toml.loads(raw)
        if not isinstance(parsed, dict):
            raise TypeError("TOML root must be a table")
    except Exception as exc:  # noqa: BLE001
        return web.json_response(
            {"ok": False, "error": f"TOML syntax error: {exc}"}, status=400
        )
    vpath.write_text(raw, encoding="utf-8")
    return web.json_response({"ok": True, **_variant_config_payload(variant, preset)})


async def handle_clean_keys(request: web.Request) -> web.Response:
    variant = request.match_info["variant"]
    try:
        _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    removed = cio.remove_unknown_dataset_keys(variant)
    preset = request.query.get("preset") or get_setting("hardware_preset", "")
    return web.json_response(
        {"ok": True, "removed": removed, **_variant_config_payload(variant, preset)}
    )


async def handle_clone_variant(request: web.Request) -> web.Response:
    body = await request.json()
    source = (body.get("source") or "lora").strip()
    name = (body.get("name") or "").strip()
    if not _SAFE_NAME_RE.match(name):
        return web.json_response(
            {
                "ok": False,
                "error": "Variant name must start with alphanumeric and contain only A-Z, a-z, 0-9, _, -",
            },
            status=400,
        )
    try:
        src_path = _validated_variant_path(source)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not src_path.is_file():
        return web.json_response(
            {"ok": False, "error": f"Source variant not found: {source}"}, status=404
        )
    dst_path = cio.custom_variant_path(name)
    if dst_path.exists():
        return web.json_response(
            {"ok": False, "error": f"Variant already exists: {name}"}, status=409
        )
    CUSTOM_VARIANTS_DIR.mkdir(parents=True, exist_ok=True)
    doc = cio._load(src_path)
    meta = dict(doc.get("variant") or {})
    meta["label"] = body.get("label") or name
    meta.setdefault("family", cio.variant_metadata(source).get("family", "lora"))
    doc["variant"] = meta
    cio._save(dst_path, doc)
    return web.json_response({"ok": True, "name": f"custom/{name}", "families": _all_variants_payload()})


async def handle_delete_variant(request: web.Request) -> web.Response:
    name = request.match_info["name"]
    try:
        path = _validated_variant_path(name, custom_only=True)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if path.is_file():
        path.unlink()
    return web.json_response({"ok": True, "deleted": name, "families": _all_variants_payload()})


async def handle_preflight(request: web.Request) -> web.Response:
    variant = request.match_info["variant"]
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response({"ok": False, "error": f"Unknown variant: {variant}"}, status=404)
    body = await request.json() if request.can_read_body else {}
    preset = body.get("preset") or get_setting("hardware_preset", "")
    merged, _ = cio.merged_gui_variant_preset(variant, preset)
    scoped = sub.scoped_paths(merged)
    cdir = sub.cache_dir(scoped)
    require_pe, pe_encoder = sub.repa_requirements(scoped)
    counts = count_preprocess_caches(cdir, pe_encoder=pe_encoder)
    has_core = counts["latents"] > 0 or counts["te"] > 0
    needs_preprocess = (not has_core) or (require_pe and counts["pe"] == 0)

    ckpt = find_resumable_checkpoint(scoped)
    return web.json_response(
        {
            "ok": True,
            "variant": variant,
            "preset": preset,
            "cache_dir": str(cdir),
            "cache_counts": counts,
            "require_pe": require_pe,
            "pe_encoder": pe_encoder,
            "needs_preprocess": needs_preprocess,
            "resumable_checkpoint": (
                {"state_dir": str(ckpt[0]), "step": ckpt[1]} if ckpt else None
            ),
        }
    )


async def handle_wipe_checkpoint(request: web.Request) -> web.Response:
    body = await request.json()
    variant = body.get("variant")
    preset = body.get("preset") or get_setting("hardware_preset", "")
    if not variant:
        return web.json_response({"ok": False, "error": "variant required"}, status=400)
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response({"ok": False, "error": f"Unknown variant: {variant}"}, status=404)
    merged, _ = cio.merged_gui_variant_preset(variant, preset)
    ckpt = find_resumable_checkpoint(sub.scoped_paths(merged))
    if ckpt is not None:
        if not ckpt[0].resolve().is_relative_to(ROOT.resolve()):
            return web.json_response({"ok": False, "error": "Checkpoint path outside repo"}, status=400)
        wipe_resumable_checkpoint(ckpt[0])
    return web.json_response({"ok": True, "wiped": ckpt is not None})


async def handle_submit_train(request: web.Request) -> web.Response:
    try:
        return await submit_train(await request.json())
    except (ValueError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def submit_train(body: dict, *, pipeline: bool = False) -> web.Response:
    if not isinstance(body, dict):
        raise TypeError("Expected an object")
    timing = schedule(body)
    variant = body.get("variant")
    preset = body.get("preset") or get_setting("hardware_preset") or "default"
    chain_preprocess = bool(body.get("chain_preprocess", False))
    preprocess_overrides = body.get("preprocess_overrides") or {}

    if not isinstance(variant, str) or not re.fullmatch(r"(?:custom/)?[\w-]+", variant):
        raise ValueError(f"Unknown variant: {variant}")
    recipe = None
    if pipeline:
        recipe_id = _PIPELINE_RECIPE_ALIASES.get(variant, variant)
        recipe = next((r for r in _RECIPES if r["id"] == recipe_id), None)
    actual_variant = recipe["base_variant"] if recipe else variant
    if not cio.variant_path(actual_variant).is_file():
        return web.json_response(
            {"ok": False, "error": f"Unknown variant: {variant}"}, status=400
        )
    custom = preset in presets.anima_custom()
    if not custom and preset not in cio.list_presets():
        raise ValueError(f"Unknown preset: {preset}")
    daemon_preset = "default" if custom else preset
    merged, _ = cio.merged_gui_variant_preset(actual_variant, preset)
    if recipe:
        merged.update(recipe.get("overrides") or {})
    if pipeline:
        if body.get("path_scope"):
            scope = sub.normalize_path_scope(body["path_scope"])
            if not scope:
                raise ValueError("Invalid path_scope")
            merged["path_scope"] = scope
        if body.get("output_name"):
            if any(ch in body["output_name"] for ch in "/\\") or body["output_name"] in (".", ".."):
                raise ValueError("Invalid output_name")
            merged["output_name"] = body["output_name"]
    else:
        set_setting("hardware_preset", preset)
    env = custom_model_env()
    # Keep GUI metadata out of the flat training config. Chained jobs inherit captured_env.
    env.update(ANIMA_GUI_PRESET=preset, ANIMA_GUI_VARIANT=variant)
    if scope := sub.normalize_path_scope(merged.get("path_scope")):
        env["ANIMA_GUI_PATH_SCOPE"] = scope
    apply_anima_paths(merged, env)
    train_snap = sub.training_snapshot(actual_variant, merged, preprocess_overrides)
    # The short Hydra recipes use "hydra" on the queue. The pinned snapshot
    # still comes from hydralora.toml, the only Hydra config on disk.
    method = "hydra" if recipe and variant in ("hydra_moe", "hydra_global") else actual_variant

    try:
        if chain_preprocess:
            pp_env = sub.preprocess_env(actual_variant, daemon_preset, env)
            pp_snap = sub.preprocess_snapshot(merged, preprocess_overrides)
            chain = sub.chain_train_spec(method, daemon_preset, config_snapshot=train_snap)
            result = await asyncio.to_thread(
                gui_daemon.submit_command,
                label=f"preprocess→{variant}",
                argv=[sys.executable, str(ROOT / "tasks.py"), "preprocess"],
                extra_env=pp_env,
                chain_train=chain,
                config_snapshot=pp_snap,
                **timing,
            )
            return web.json_response(
                {"ok": True, "job_id": extract_job_id(result), "chained": True}
            )
        result = await asyncio.to_thread(
            gui_daemon.submit_training,
            method=method,
            preset=daemon_preset,
            extra_env=env,
            **timing,
            methods_subdir=sub.METHODS_SUBDIR,
            config_snapshot=train_snap,
        )
        return web.json_response({"ok": True, "job_id": extract_job_id(result), "chained": False})
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


_ANIMA_TEST_SETTINGS_KEY = "anima_test"


@dataclasses.dataclass
class AnimaTestForm:
    """Torch-free GUI form over ``inference.py`` / ``GenerationRequest``."""

    prompt: str = _f(
        "masterpiece, best quality, 1girl, solo, blue eyes, smiling",
        "Positive prompt for test generation.",
        multiline=True,
    )
    negative_prompt: str = _f(
        "worst quality, low quality, blurry",
        "Negative prompt (ignored when guidance_scale <= 1.0).",
        multiline=True,
    )
    lora_weight: str = _f(
        "",
        "Optional LoRA .safetensors path (leave blank to run base DiT only).",
    )
    lora_multiplier: float = _f(1.0, "LoRA adapter weight scale.")
    width: int = _f(1024, "Output image width in pixels (multiple of 16).")
    height: int = _f(1024, "Output image height in pixels (multiple of 16).")
    infer_steps: int = _f(30, "Denoising steps (use 4 for Turbo student LoRA).")
    guidance_scale: float = _f(4.0, "Classifier-free guidance scale (use 1.0 for Turbo).")
    flow_shift: float = _f(3.0, "Flow-matching timestep shift.")
    sampler: str = _f("euler", "Sampler algorithm.", choices=("euler", "er_sde", "lcm"))
    seed: int | None = _f(1234, "Random seed (blank = random each run).")
    out_dir: str = _f("output/test", "Folder where timestamped test runs are saved.")
    stream: str = _f("fp32", "Residual stream precision.", choices=("fp32", "bf16"), advanced=True)
    int8: bool = _f(False, "Run frozen DiT linears in int8.", advanced=True)
    decoder: str = _f("vae", "Latent decoder.", choices=("vae", "pixel_head"), advanced=True)
    pixel_head: str = _f("", "Optional custom pixel head weight path.", advanced=True)
    spectrum: bool = _f(False, "Enable Spectrum cache acceleration.", advanced=True)
    dave: bool = _f(False, "Enable DAVE DC attenuation (--dave auto).", advanced=True)
    smc_cfg: bool = _f(False, "Enable sliding-mode CFG (--smc_cfg).", advanced=True)
    dit: str = _f("", "Override base DiT checkpoint path (blank = catalog default).", advanced=True)
    vae: str = _f("", "Override VAE checkpoint path (blank = catalog default).", advanced=True)
    text_encoder: str = _f("", "Override Qwen3-0.6B text encoder path.", advanced=True)
    vocab_pack: str = _f("", "Override CJK vocab pack path prefix.", advanced=True)
    no_vocab_pack: bool = _f(False, "Disable CJK vocab pack.", advanced=True)


def _anima_test_argv(form: AnimaTestForm, save_dir: Path) -> list[str]:
    extra: list[str] = []
    if form.int8:
        extra.append("--int8")
    if form.spectrum:
        extra.append("--spectrum")
    if form.dave:
        extra += ["--dave", "auto"]
    if form.smc_cfg:
        extra.append("--smc_cfg")
    req = GenerationRequest(
        prompt=form.prompt,
        negative_prompt=form.negative_prompt,
        image_size=(int(form.height), int(form.width)),
        infer_steps=int(form.infer_steps),
        guidance_scale=float(form.guidance_scale),
        flow_shift=float(form.flow_shift),
        sampler=form.sampler,
        seed=form.seed,
        lora_weight=(form.lora_weight,) if form.lora_weight.strip() else None,
        lora_multiplier=float(form.lora_multiplier) if form.lora_weight.strip() else None,
        stream=form.stream or None,
        decoder=form.decoder or None,
        pixel_head=form.pixel_head.strip() or None,
        dit=form.dit.strip() or None,
        vae=form.vae.strip() or None,
        text_encoder=form.text_encoder.strip() or None,
        vocab_pack=form.vocab_pack.strip() or None,
        no_vocab_pack=bool(form.no_vocab_pack),
        save_path=str(save_dir),
        extra_argv=tuple(extra),
    )
    return [sys.executable, str(ROOT / "inference.py"), *req.to_argv()]


async def handle_anima_test_state(_request: web.Request) -> web.Response:
    def _build() -> dict:
        saved = get_setting(_ANIMA_TEST_SETTINGS_KEY, {}) or {}
        values = {**dataclasses.asdict(AnimaTestForm()), **saved}
        out_dir = resolve_under_home(values.get("out_dir") or AnimaTestForm().out_dir)
        return {
            "ok": True,
            "hardware_preset": get_setting("hardware_preset", ""),
            "schema": request_schema(AnimaTestForm),
            "values": values,
            "test_runs": list_test_runs(out_dir),
        }

    return web.json_response(await asyncio.to_thread(_build))


async def handle_anima_test_save(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        return web.json_response({"ok": False, "error": "Expected an object"}, status=400)
    values = body.get("values") if isinstance(body.get("values"), dict) else body
    set_setting(_ANIMA_TEST_SETTINGS_KEY, values)
    return web.json_response({"ok": True, "saved": values})


async def handle_anima_test_run(request: web.Request) -> web.Response:
    body = await request.json()
    if not isinstance(body, dict):
        return web.json_response({"ok": False, "error": "Expected an object"}, status=400)
    raw = body.get("values") if isinstance(body.get("values"), dict) else body
    try:
        timing = schedule(body)
        form = coerce_for_cls(AnimaTestForm, raw)
    except (ValueError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    base_dir = resolve_under_home(form.out_dir or AnimaTestForm().out_dir)
    save_dir = base_dir / stamp
    argv = _anima_test_argv(form, save_dir)
    env = custom_model_env()
    try:
        result = await asyncio.to_thread(
            gui_daemon.submit_command,
            label="anima-test",
            argv=argv,
            extra_env=env,
            config_snapshot=sub.clean_snapshot(dataclasses.asdict(form)),
            **timing,
        )
        job_id = extract_job_id(result)
        return web.json_response(
            {"ok": True, "job_id": job_id, "jobs": [{"job_id": job_id, "label": "anima-test"}]}
        )
    except gui_daemon.DaemonUnavailable as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_sync_source(request: web.Request) -> web.Response:
    """Bidirectional in-memory sync between form values and TOML source without writing disk."""
    variant = request.match_info["variant"]
    try:
        vpath = _validated_variant_path(variant)
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    if not vpath.is_file():
        return web.json_response({"ok": False, "error": f"Unknown variant: {variant}"}, status=404)
    body = await request.json()
    preset = body.get("preset") or get_setting("hardware_preset", "")
    direction = body.get("direction")

    all_presets = cio._load_all_presets()
    all_presets.update({k: row["values"] for k, row in presets.anima_custom().items()})
    preset_overlay = copy.deepcopy(all_presets.get(preset, {})) if preset else {}
    base = {
        "sample_prompts": [],
        "sample_every_n_epochs": 0,
        "sample_at_first": False,
        "sample_decode_inline": "false",
        **cio._load_base(),
    }

    if direction == "form_to_toml":
        values = body.get("values")
        if not isinstance(values, dict):
            return web.json_response({"ok": False, "error": "values must be a dict"}, status=400)
        vals = {k: v for k, v in values.items() if k not in cio._SKIP}
        method_orig = cio._load(vpath)
        new_doc = vf.variant_from_form(
            method_orig,
            vals.keys(),
            lambda k, d: vals.get(k, d),
            base=base,
            preset_overlay=preset_overlay,
            extras=None,
        )
        return web.json_response({"ok": True, "raw_toml": toml.dumps(new_doc)})

    if direction == "toml_to_form":
        raw = body.get("raw_toml")
        if not isinstance(raw, str):
            return web.json_response({"ok": False, "error": "raw_toml must be a string"}, status=400)
        try:
            parsed = toml.loads(raw)
            if not isinstance(parsed, dict):
                raise TypeError("TOML root must be a table")
        except Exception as exc:  # noqa: BLE001
            return web.json_response({"ok": False, "error": f"TOML syntax error: {exc}"}, status=400)
        merged = {**base, **preset_overlay}
        origins: dict[str, str] = {k: "base" for k in base}
        for k in preset_overlay:
            if k != "gui":
                origins[k] = "preset"
        for k, v in parsed.items():
            if k == "variant":
                continue
            merged[k] = v
            origins[k] = "method"
        basic_groups, adv_groups = vf.group_fields(
            {k: v for k, v in merged.items() if k not in cio._SKIP}
        )
        return web.json_response(
            {
                "ok": True,
                "merged": merged,
                "origins": origins,
                "basic_groups": basic_groups,
                "advanced_groups": adv_groups,
            }
        )

    return web.json_response(
        {"ok": False, "error": "direction must be form_to_toml or toml_to_form"}, status=400
    )


def register(app: web.Application) -> None:
    app.router.add_get("/api/anima/variants", handle_list_variants)
    app.router.add_get("/api/anima/test/state", handle_anima_test_state)
    app.router.add_post("/api/anima/test/save", handle_anima_test_save)
    app.router.add_post("/api/anima/test/run", handle_anima_test_run)
    task = "/api/anima/easycontrol/tasks/{task}"
    app.router.add_get(task, handle_task_config)
    app.router.add_post(task + "/save", handle_task_config)
    app.router.add_post(task + "/train", handle_task_train)
    app.router.add_post("/api/anima/config/{variant:.+}/save", handle_save_config)
    app.router.add_post("/api/anima/config/{variant:.+}/toml", handle_save_raw_toml)
    app.router.add_post("/api/anima/config/{variant:.+}/sync-source", handle_sync_source)
    app.router.add_post("/api/anima/config/{variant:.+}/clean-keys", handle_clean_keys)
    app.router.add_get("/api/anima/config/{variant:.+}", handle_get_config)
    app.router.add_post("/api/anima/variants/clone", handle_clone_variant)
    app.router.add_delete("/api/anima/variants/{name:.+}", handle_delete_variant)
    app.router.add_post("/api/anima/preflight/{variant:.+}", handle_preflight)
    app.router.add_post("/api/anima/checkpoint/wipe", handle_wipe_checkpoint)
    app.router.add_post("/api/anima/train", handle_submit_train)
