"""Qt-free MOSS-Image form metadata: int8 / bf16 model plans, Train recipes,
and i2i task definitions / cache probes."""

from __future__ import annotations

import dataclasses
import json
import tomllib
from pathlib import Path
from typing import ClassVar

from library.env import resolve_under_home
from library.moss.requests import (
    I2I_CACHE,
    CacheRequest,
    GenerateRequest,
    TrainRequest,
    i2i_config,
)
from library.moss.scan import TE_SUFFIX, VIS_SUFFIX, cache_counts

# (item, config, the fields that tell the recipe apart). The first item is the
# fallback when no other recipe's fields match.
RECIPES = (
    ("lora", "configs/moss/lora.toml", ()),
    ("selective", "configs/moss/lora_selective.toml", ("up_init",)),
    ("selfdistill", "configs/moss/selfdistill.toml", ("distill",)),
)
# Kept when a recipe is picked: paths, the variant, and the plan's fields.
_RECIPE_KEEP = {"cache", "output", "model", "model_dir", "dit", "vae", "trigger"}

# The reference tokens make the request defaults OOM; the i2i configs' plan.
_I2I_INT8 = {
    "blocks_to_swap": 36,
    "activation_memory_budget": 0.07,
    "int8_save": False,
}

I2I_LABELS = (
    "moss-i2i-stage",
    "moss-i2i-cache",
    "moss-i2i-train",
    "moss-i2i-test",
)
I2I_SETTINGS_KEY = "moss_gui_i2i"
T2I_SETTINGS_KEY = "moss_gui"


@dataclasses.dataclass
class StageRequest:
    """``make i2i-stage`` as a daemon job; ``TASK`` rides in the env."""

    SCRIPT: ClassVar[str] = "tasks.py"

    def to_argv(self) -> list[str]:
        return ["i2i-stage"]


def train_plans(seed: dict | None = None) -> dict[str, dict]:
    """int8: request defaults (with ``_I2I_INT8`` on i2i). bf16:
    ``configs/moss/lora_bf16.toml`` under the task's ``seed`` on i2i."""
    config = resolve_under_home("configs/moss/lora_bf16.toml")
    bf16 = tomllib.loads(config.read_text(encoding="utf-8"))
    defaults = TrainRequest()
    bf16 = {k: getattr(defaults, k) for k in _I2I_INT8} | bf16
    int8 = {k: getattr(defaults, k) for k in bf16}
    if seed is not None:
        int8 |= _I2I_INT8
    return {
        "int8": int8,
        "bf16": {k: (seed or {}).get(k, v) for k, v in bf16.items()},
    }


def generate_plans(seed: dict | None = None) -> dict[str, dict]:
    """int8: request defaults. bf16: bf16 DiT and stream under ``seed``."""
    seed = seed or {}
    defaults = GenerateRequest()
    bf16 = {"int8": "off", "stream": "bf16", "blocks_to_swap": 0}
    return {
        "int8": {k: getattr(defaults, k) for k in bf16},
        "bf16": {k: seed.get(k, v) for k, v in bf16.items()},
    }


def recipe_configs() -> dict[str, dict]:
    """Load all built-in MOSS Train recipes as dicts of field values."""
    return {
        key: TrainRequest.load_config(resolve_under_home(path))
        for key, path, _ in RECIPES
    }


def recipe_patch(recipe_key: str) -> dict:
    """Return the exact field patch applied when selecting *recipe_key*."""
    defaults = TrainRequest()
    configs = recipe_configs()
    if recipe_key not in configs:
        raise KeyError(f"Unknown MOSS recipe: {recipe_key}")
    keep = _RECIPE_KEEP | set(train_plans()["bf16"])
    keys = {k for c in configs.values() for k in c} - keep
    chosen = configs[recipe_key]
    return {k: chosen.get(k, getattr(defaults, k)) for k in keys}


def match_recipe(values: dict) -> str:
    """Detect which recipe best matches *values* using each recipe's marker fields."""
    configs = recipe_configs()
    current = RECIPES[0][0]
    for key, _, markers in RECIPES[1:]:
        if markers and all(values.get(m) == configs[key].get(m) for m in markers):
            current = key
    return current


def teacher_cache_needed(train_values: dict, cache_values: dict | None = None) -> bool:
    """True when self-distill is enabled and teacher embeds are missing/stale."""
    distill = str(train_values.get("distill") or "").strip().lower()
    if distill in ("", "off", "false", "none"):
        return False
    cache_dir = resolve_under_home(
        (cache_values or {}).get("out") or train_values.get("cache") or CacheRequest().out
    )
    if not cache_dir.is_dir():
        return True
    te_files = list(cache_dir.glob(f"*{TE_SUFFIX}"))
    if not te_files:
        return True
    for te in te_files:
        stem = te.name[: -len(TE_SUFFIX)]
        vis = cache_dir / f"{stem}{VIS_SUFFIX}"
        if not vis.is_file() or vis.stat().st_mtime < te.stat().st_mtime:
            return True
    return False


def list_i2i_tasks() -> list[str]:
    return [t for t in I2I_CACHE if i2i_config(t, "cache").is_file()]


def i2i_task_seeds(task: str) -> dict[str, dict]:
    cache_cls = I2I_CACHE[task]

    def _seed(cls, kind: str) -> dict:
        path = i2i_config(task, kind)
        return cls.load_config(path) if path.is_file() else {}

    return {
        "cache": _seed(cache_cls, "cache"),
        "train": _seed(TrainRequest, "train"),
        "test": _seed(GenerateRequest, "generate"),
    }


def i2i_staged_count(req) -> tuple[int | None, Path]:
    """Count staged pairs/images for *req*, or None if missing."""
    if getattr(req, "pairs", ""):
        path = resolve_under_home(req.pairs)
        if not path.is_file():
            return None, path
        rows = path.read_text(encoding="utf-8").splitlines()
        return sum(1 for r in rows if r.strip()), path
    path = resolve_under_home(getattr(req, "staging", "") or req.src)
    if not path.is_dir():
        return None, path
    return sum(1 for _ in path.rglob("*.png")), path


def test_manifest_records(run_dir: Path) -> list[dict]:
    manifest = run_dir / "manifest.json"
    if not manifest.is_file():
        return []
    try:
        return json.loads(manifest.read_text(encoding="utf-8")).get("images", [])
    except (OSError, json.JSONDecodeError):
        return []


def moss_cached_samples(settings: dict) -> int:
    """Count cached MOSS samples for telemetry without exposing library.moss to Anima modules."""
    moss = settings.get(T2I_SETTINGS_KEY) or {}
    out = resolve_under_home((moss.get("cache") or {}).get("out") or CacheRequest().out)
    return cache_counts(out).samples
