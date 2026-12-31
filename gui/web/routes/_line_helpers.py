"""Shared schema reflection, coercion, and test-run gallery helpers for line routes."""

from __future__ import annotations

import dataclasses
import json
import logging
import math
from collections import OrderedDict
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, get_args, get_type_hints

import imagesize

from gui.core.paths import ROOT


def nullable_type(ftype: Any) -> type:
    return next((t for t in get_args(ftype) if t in (int, float, str)), str)


def field_type_name(val: Any, ftype: Any) -> str:
    if isinstance(val, bool):
        return "bool"
    if isinstance(val, int):
        return "int"
    if isinstance(val, float):
        return "float"
    if isinstance(val, (list, tuple)):
        return "list"
    if val is None:
        return nullable_type(ftype).__name__
    return "str"


def request_schema(cls, *, task_filter: str | None = None) -> list[dict]:
    defaults = cls()
    hints = get_type_hints(cls)
    fields = []
    for f in dataclasses.fields(cls):
        meta = dict(f.metadata)
        ftask = meta.get("task")
        if task_filter is not None and ftask is not None and ftask != task_filter:
            continue
        default_val = getattr(defaults, f.name)
        fields.append(
            {
                "name": f.name,
                "type": field_type_name(default_val, hints[f.name]),
                "nullable": default_val is None,
                "default": (
                    list(default_val)
                    if isinstance(default_val, tuple)
                    else default_val
                ),
                "help": meta.get("help") or "",
                "choices": list(meta["choices"]) if meta.get("choices") else None,
                "advanced": bool(meta.get("advanced", False)),
                "multiline": bool(meta.get("multiline", False)),
            }
        )
    return fields


def coerce_for_cls(cls, values: dict) -> Any:
    defaults = cls()
    hints = get_type_hints(cls)
    kwargs = {}
    for f in dataclasses.fields(cls):
        if f.name not in values:
            continue
        raw = values[f.name]
        default_val = getattr(defaults, f.name)
        if default_val is None:
            if raw is None or raw == "":
                continue
            kwargs[f.name] = nullable_type(hints[f.name])(raw)
        elif isinstance(default_val, bool):
            kwargs[f.name] = bool(raw)
        elif isinstance(default_val, int):
            kwargs[f.name] = int(raw) if raw != "" and raw is not None else default_val
        elif isinstance(default_val, float):
            kwargs[f.name] = float(raw) if raw != "" and raw is not None else default_val
        elif isinstance(default_val, tuple):
            kwargs[f.name] = tuple(raw) if isinstance(raw, list) else raw
        else:
            kwargs[f.name] = "" if raw is None else str(raw)
    return cls(**kwargs)


def _rel_media(path_val: str, run_dir: Path) -> str:
    cand = Path(path_val)
    if not cand.is_absolute():
        cand = (run_dir / cand).resolve()
    try:
        return cand.relative_to(ROOT.resolve()).as_posix()
    except ValueError:
        return str(cand)


def _qwen_manifest_records(run_dir: Path) -> list[dict]:
    """Read Qwen-Image-2.1 manifest.json and group A/B multiplier variants per prompt."""
    manifest = run_dir / "manifest.json"
    if not manifest.is_file():
        return []
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    raw_images = data.get("images") if isinstance(data, dict) else None
    if not isinstance(raw_images, list) or not raw_images:
        return []

    grouped: OrderedDict[tuple[str, Any], list[dict]] = OrderedDict()
    for entry in raw_images:
        if not isinstance(entry, dict) or not entry.get("file"):
            continue
        prompt = str(entry.get("prompt") or "")
        seed = entry.get("seed")
        key = (prompt, seed)
        grouped.setdefault(key, []).append(
            {
                "path": _rel_media(str(entry["file"]), run_dir),
                "multiplier": entry.get("multiplier"),
            }
        )

    records: list[dict] = []
    for (prompt, seed), variants in grouped.items():
        if len(variants) == 2 and any(v.get("multiplier") == 0.0 for v in variants):
            base = next(v for v in variants if v.get("multiplier") == 0.0)
            lora = next(v for v in variants if v is not base)
            records.append(
                {
                    "ref": base["path"],
                    "ref_label": f"×{base['multiplier']}",
                    "output": lora["path"],
                    "output_label": f"×{lora['multiplier']}",
                    "prompt": prompt,
                    "seed": seed,
                    "variants": variants,
                }
            )
        elif len(variants) > 1:
            records.append(
                {
                    "output": variants[0]["path"],
                    "prompt": prompt,
                    "seed": seed,
                    "variants": [
                        {
                            "path": v["path"],
                            "label": (
                                f"×{v['multiplier']}"
                                if v.get("multiplier") is not None
                                else ""
                            ),
                        }
                        for v in variants
                    ],
                }
            )
        else:
            v = variants[0]
            records.append(
                {
                    "image": v["path"],
                    "prompt": prompt,
                    "seed": seed,
                    "caption": (
                        f"×{v['multiplier']} {prompt}".strip()
                        if v.get("multiplier") is not None
                        else prompt
                    ),
                }
            )
    return records


def list_test_runs(
    base_dir: Path,
    *,
    limit: int = 12,
    manifest_reader=None,
    qwen_manifest: bool = False,
) -> list[dict]:
    """List recent test generation folders under ``base_dir``."""
    if not base_dir.is_dir():
        return []
    runs = []
    for p in sorted(base_dir.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
        if not p.is_dir():
            continue
        manifest = p / "manifest.json"
        records: list[dict] = []
        if qwen_manifest and manifest.is_file():
            records = _qwen_manifest_records(p)
        elif manifest_reader is not None and manifest.is_file():
            raw = manifest_reader(p)
            for rec in raw:
                item = dict(rec)
                for key in ("image", "output", "ref", "cond"):
                    if item.get(key):
                        item[key] = _rel_media(str(item[key]), p)
                records.append(item)
        if not records:
            imgs = [
                _rel_media(str(f), p)
                for f in sorted(p.glob("*.png")) + sorted(p.glob("*.webp"))
            ]
            if not imgs:
                continue
            records = [{"image": img, "caption": Path(img).stem} for img in imgs]
        try:
            rel_dir = p.relative_to(ROOT).as_posix()
        except ValueError:
            rel_dir = str(p)
        runs.append(
            {
                "name": p.name,
                "dir": rel_dir,
                "mtime": p.stat().st_mtime,
                "images": records[:24],
            }
        )
        if len(runs) >= limit:
            break
    return runs


def moss_target_size(width: int, height: int, resolution: int) -> tuple[int, int]:
    """Match ``library.moss.caching.images.target_size`` (stride 16, torch-free)."""
    stride = 16
    cap = resolution * resolution
    if (
        width % stride == 0
        and height % stride == 0
        and width * height <= cap * 1.10
    ):
        return width, height
    area = min(cap, width * height)
    aspect = width / height
    out_w = round(math.sqrt(area * aspect) / stride) * stride
    out_h = round(math.sqrt(area / aspect) / stride) * stride
    cap_w = (width // stride) * stride or stride
    cap_h = (height // stride) * stride or stride
    return max(stride, min(int(out_w), cap_w)), max(stride, min(int(out_h), cap_h))


def qwen_target_size(width: int, height: int, resolution: int) -> tuple[int, int]:
    """Match diffusers' ``calculate_dimensions(resolution², w/h)`` (stride 32, torch-free)."""
    stride = 32
    area = resolution * resolution
    ratio = width / height
    out_w = math.sqrt(area * ratio)
    out_h = out_w / ratio
    return (
        max(stride, int(round(out_w / stride) * stride)),
        max(stride, int(round(out_h / stride) * stride)),
    )


def build_size_preview(
    images: Sequence[Path],
    source_dir: str,
    resolution: int,
    size_fn: Callable[[int, int, int], tuple[int, int]],
    *,
    limit: int = 24,
) -> dict:
    """Compute target encode dimensions for ``images`` using fast header-only reads."""
    bucket_counts: dict[str, int] = {}
    items: list[dict] = []
    root_resolved = ROOT.resolve()
    capped_limit = max(1, min(int(limit), 60))

    for idx, p in enumerate(images):
        try:
            w, h = imagesize.get(p)
        except Exception:  # noqa: BLE001
            logging.getLogger(__name__).debug("Cannot read image size for %s", p, exc_info=True)
            continue
        if w <= 0 or h <= 0:
            continue
        bw, bh = size_fn(int(w), int(h), resolution)
        bkey = f"{bw}x{bh}"
        bucket_counts[bkey] = bucket_counts.get(bkey, 0) + 1
        if idx < capped_limit:
            try:
                rel: str | None = p.resolve().relative_to(root_resolved).as_posix()
            except ValueError:
                rel = None
            items.append(
                {
                    "name": p.name,
                    "rel_path": rel,
                    "orig_w": int(w),
                    "orig_h": int(h),
                    "target_w": bw,
                    "target_h": bh,
                    "tier": resolution,
                }
            )

    return {
        "ok": True,
        "source_dir": source_dir,
        "total_images": len(images),
        "buckets": dict(sorted(bucket_counts.items(), key=lambda kv: -kv[1])),
        "items": items,
    }
