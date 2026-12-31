"""Qt-free on-disk probes: resumable checkpoints, preprocess caches, LoRA adapter
bakeability, MCP registration snippets, guidebook paths, and sample discovery."""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from gui.core.paths import IMAGE_EXTS, ROOT
from gui.i18n import current_language, t
from library.io.cache_names import count_preprocess_caches  # noqa: F401

_GUIDELINES = ROOT / "docs" / "guidelines"
_GUIDEBOOK_BY_LANG: dict[str, Path] = {
    "en": _GUIDELINES / "guidebook.md",
    "ko": _GUIDELINES / "가이드북.md",
    "cn": _GUIDELINES / "指南书.md",
    "ja": _GUIDELINES / "ガイドブック.md",
}
_MOSS_GUIDEBOOK_BY_LANG: dict[str, Path] = {
    "en": _GUIDELINES / "moss-guidebook.md",
    "ko": _GUIDELINES / "moss-가이드북.md",
    "cn": _GUIDELINES / "moss-指南书.md",
    "ja": _GUIDELINES / "moss-ガイドブック.md",
}


def guidebook_path(mode: str = "anima", lang: str | None = None) -> Path:
    table = _MOSS_GUIDEBOOK_BY_LANG if mode == "moss" else _GUIDEBOOK_BY_LANG
    code = lang or current_language()
    p = table.get(code, table["en"])
    return p if p.is_file() else table["en"]


def find_resumable_checkpoint(merged: dict) -> tuple[Path, int] | None:
    """Return ``(state_dir, current_step)`` when an auto-resumable checkpoint
    exists on disk for *merged*, else ``None``."""
    if not merged.get("checkpointing_epochs"):
        return None
    output_dir = merged.get("output_dir")
    output_name = merged.get("output_name") or "last"
    if not output_dir:
        return None
    state_dir = ROOT / output_dir / f"{output_name}-checkpoint-state"
    train_state_file = state_dir / "train_state.json"
    if not train_state_file.is_file():
        return None
    try:
        data = json.loads(train_state_file.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    step = int(data.get("current_step", 0))
    return state_dir, step


def wipe_resumable_checkpoint(state_dir: Path) -> None:
    """Delete *state_dir* and its sibling safetensors sidecar so training starts fresh."""
    resolved = state_dir.resolve()
    if not resolved.is_relative_to(ROOT.resolve()):
        raise ValueError(f"Checkpoint path escapes repository root: {state_dir}")
    sidecar = resolved.parent / f"{resolved.name.removesuffix('-state')}.safetensors"
    if resolved.exists():
        shutil.rmtree(resolved)
    if sidecar.is_file():
        sidecar.unlink()


def scan_adapter(path: Path) -> dict:
    """Read safetensors keys (torch-free via numpy framework) and classify bakeability."""
    try:
        from safetensors import safe_open
    except ImportError:
        return {
            "verdict": "safetensors not installed",
            "severity": "unknown",
            "details": [],
            "counts": {},
        }

    counts = {
        "lora_down": 0,
        "lora_up_weight": 0,
        "lora_ups": 0,
        "postfix": 0,
        "other": 0,
    }
    metadata_mode: str | None = None
    metadata: dict[str, str] = {}
    try:
        with safe_open(str(path), framework="np") as f:
            keys = list(f.keys())
            try:
                metadata = f.metadata() or {}
                metadata_mode = metadata.get("ss_mode")
            except Exception:  # noqa: BLE001
                metadata_mode = None
    except Exception as exc:  # noqa: BLE001
        return {
            "verdict": f"unreadable: {exc!s}",
            "severity": "unknown",
            "details": [],
            "counts": {},
        }

    is_postfix = metadata_mode in {"postfix", "postfix_exp", "postfix_func", "cond"}
    for k in keys:
        if k.endswith(".lora_up_weight"):
            counts["lora_up_weight"] += 1
        elif ".lora_ups." in k:
            counts["lora_ups"] += 1
        elif k.endswith(".lora_down.weight"):
            counts["lora_down"] += 1
        elif is_postfix:
            counts["postfix"] += 1
        else:
            counts["other"] += 1

    details: list[str] = []
    if counts["lora_down"]:
        details.append(f"{counts['lora_down']} LoRA keys")
    if counts["lora_up_weight"] or counts["lora_ups"]:
        n = counts["lora_up_weight"] + counts["lora_ups"]
        details.append(f"{n} HydraLoRA keys")
    if counts["postfix"]:
        details.append(f"{counts['postfix']} {metadata_mode} keys")

    is_hydra = bool(counts["lora_up_weight"] or counts["lora_ups"])
    is_postfix_only = is_postfix and not counts["lora_down"]
    has_lora_like = bool(counts["lora_down"])

    if is_hydra:
        verdict = t("merge_verdict_hydra")
        severity = "block"
    elif is_postfix_only:
        verdict = t("merge_verdict_postfix_only")
        severity = "block"
    elif has_lora_like:
        verdict = t("merge_verdict_ready")
        severity = "ok"
    else:
        verdict = t("merge_verdict_unknown")
        severity = "unknown"

    size_bytes = path.stat().st_size if path.is_file() else 0
    return {
        "verdict": verdict,
        "severity": severity,
        "details": details,
        "counts": counts,
        "metadata": {
            k: metadata[k]
            for k in ("ss_mode", "ss_num_blocks", "ss_network_dim", "ss_network_alpha")
            if k in metadata
        },
        "size_bytes": size_bytes,
    }


def mcp_snippets() -> dict[str, str]:
    """Return copyable Claude Code CLI command and client-agnostic mcpServers JSON."""
    venv_python = (
        ROOT
        / ".venv"
        / ("Scripts/python.exe" if sys.platform == "win32" else "bin/python")
    )
    bridge = ROOT / "anima_daemon" / "mcp.py"

    def _q(p: Path) -> str:
        return f'"{p}"' if " " in str(p) else str(p)

    cli = f"claude mcp add anima-daemon -- {_q(venv_python)} {_q(bridge)}"
    cfg = {
        "mcpServers": {
            "anima-daemon": {"command": str(venv_python), "args": [str(bridge)]}
        }
    }
    return {
        "cli": cli,
        "json": json.dumps(cfg, indent=2),
        "python": str(venv_python),
        "bridge": str(bridge),
    }


def _job_samples(items: list[dict], record: dict) -> list[dict]:
    from gui.jobs.daemon import job_summary

    config = {**job_summary(record), **job_summary(record.get("chain_train") or {})}
    directory = config.get("output_dir") or config.get("out_dir")
    output = config.get("output")
    name = config.get("output_name")
    if output:
        # MOSS stores samples next to the adapter in <stem>/samples.
        directory = str(Path(output).with_suffix(""))
        name = Path(directory).name
    scoped = []
    if directory:
        base = ROOT / directory
        scoped = [row for row in items if (ROOT / row["folder"]).is_relative_to(base)]
    if name or not directory:
        name = name or record.get("label") or record.get("method")
        if not name:
            return []
        # Anima can share one output_dir/sample across several output names.
        def matches(row):
            stem = Path(row["name"]).stem
            return (name in Path(row["folder"]).parts or stem == name
                    or stem.startswith((name + "_", name + "-")))

        matches_in_dir = [row for row in scoped if matches(row)]
        if matches_in_dir:
            return matches_in_dir
        if scoped and Path(directory).name == name:
            return scoped
        if scoped and not output:
            return []
        return [row for row in items if matches(row)]
    return scoped


def list_sample_images(limit: int = 48, job_id: str = "", folder: str = "") -> dict:
    """Count every group before filtering and limiting recent samples."""
    from gui.jobs import daemon

    items = []
    for root in ("output", "outputs", "samples"):
        base = ROOT / root
        if base.is_symlink():
            continue
        for path in base.rglob("*"):
            if path.suffix.lower() not in IMAGE_EXTS or path.is_symlink() or not path.is_file():
                continue
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            rel = path.relative_to(ROOT)
            items.append({"path": rel.as_posix(), "name": path.name, "folder": rel.parent.as_posix(), "mtime": mtime})
    items.sort(key=lambda row: row["mtime"], reverse=True)
    groups = {}
    for row in items:
        key = row["folder"]
        group = groups.setdefault(key, {"folder": key, "label": key, "count": 0, "latest_mtime": row["mtime"]})
        group["count"] += 1
    if job_id:
        record = daemon._read_job_record(job_id)
        items = _job_samples(items, record) if record else []
    matched = items[0]["folder"] if job_id and items else None
    if folder:
        items = [row for row in items if row["folder"] == folder]
    return {"items": items[:limit], "groups": list(groups.values()), "matched_job_folder": matched}
