"""Offline model destinations, optional CLI link and opt-in download entry point."""

from __future__ import annotations

import argparse
import os
import shutil
import tempfile
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Lock

from gui.core import paths
from library import downloads as DL

_LINK_LOCK = Lock()


def validated_paths(body: dict) -> dict:
    """Validate the complete patch before persisting any of it."""
    def checked(value):
        if not isinstance(value, str) or "\0" in value or (value and not value.strip()):
            raise ValueError("Expected a path or an empty string to clear it")
        return value

    patch = {}
    if "models_root" in body:
        root = checked(body["models_root"])
        if root and (paths.ROOT / root).is_file():
            raise ValueError("models_root must be a directory")
        patch["models_root"] = root
    if "asset_paths" in body:
        changes = body["asset_paths"]
        if not isinstance(changes, dict) or changes.keys() - DL.by_id().keys():
            raise ValueError("Expected an object keyed by known asset IDs")
        overrides = {**paths.get_setting("asset_paths", {}), **changes} if changes else {}
        patch["asset_paths"] = {k: v for k, v in overrides.items() if checked(v)}
    return patch


def existing_dir(path: Path) -> Path:
    return next(p for p in (path, *path.parents) if p.is_dir())


def disk_info(path: Path) -> dict:
    disk = shutil.disk_usage(existing_dir(path))
    free = disk.free / 1024**3
    return {"free_gb": free, "total_gb": disk.total / 1024**3,
                "used_pct": 100 * disk.used / disk.total if disk.total else 0.0, "low_space": free < 30}


@dataclass(frozen=True)
class Destination:
    asset: DL.Asset
    custom_path: str = ""
    direct: Path | None = None
    is_custom: bool = False

    @property
    def installed(self) -> bool:
        return self.direct.is_file() if self.direct else self.asset.installed

    def file(self, name: str) -> Path:
        return self.direct or self.asset.dest / name

    def download(self) -> None:
        if not self.direct:
            # DL.fetch prunes unrelated empty directories below dest. A user
            # directory can hold other projects, so only fetch the asset here.
            if not self.installed:
                self.asset.fetch()
            return
        if self.installed:
            return
        # Stage a renamed weight separately so an existing sibling is never overwritten.
        names = self.asset.derived or tuple(Path(n).name for n in self.asset.files)
        weight = next((n for n in names if n.endswith(".safetensors")), names[0])
        self.direct.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=self.direct.parent) as tmp:
            DL.fetch(replace(self.asset, dest=Path(tmp)))
            for name in names:
                target = self.direct if name == weight else self.direct.parent / name
                if self.asset.id == "vocab_pack" and name.endswith(".json"):
                    target = self.direct.with_suffix(".json")
                if not target.exists():
                    os.link(Path(tmp) / name, target)


class ModelPaths:
    """Resolve all assets in a request against one settings snapshot."""

    def __init__(self, settings: dict | None = None):
        settings = paths.read_gui_settings() if settings is None else settings
        self.root = settings.get("models_root") or ""
        self.overrides = settings.get("asset_paths") or {}
        self.default = DL.models_dir()
        self.directory = (paths.ROOT / self.root).resolve() if self.root else self.default

    def resolve(self, asset: DL.Asset) -> Destination:
        override = self.overrides.get(asset.id, "")
        if override:
            path = (paths.ROOT / override).resolve()
            suffixes = {Path(name).suffix for name in (*asset.files, *asset.derived)}
            if path.is_file() or (not path.exists() and path.suffix and path.suffix in suffixes):
                return Destination(replace(asset, dest=path.parent), override, path, True)
            return Destination(replace(asset, dest=path), override, is_custom=True)
        if self.root and asset.dest is not None and asset.dest.is_relative_to(self.default):
            dest = self.directory / asset.dest.relative_to(self.default)
            return Destination(replace(asset, dest=dest), is_custom=True)
        return Destination(asset)

    def link_status(self) -> dict:
        link = self.default
        linked = link.is_symlink()
        target = link.resolve() if linked else None
        reason = None
        if not self.root:
            reason = "Set models_root first"
        elif not linked and link.exists():
            reason = f"{link} already exists. Real files and directories cannot be replaced."
        elif linked and target == self.directory:
            reason = "Already linked to this models root"
        elif self.directory.is_relative_to(link) or link.is_relative_to(self.directory):
            reason = "The models link and target cannot contain one another"
        elif self.directory.exists() and not self.directory.is_dir():
            reason = "The target must be a directory"
        return {"path": str(link), "is_symlink": linked, "target": str(target) if linked else None,
                    "points_to_custom": bool(self.root and target == self.directory),
                    "can_link": reason is None, "conflict_reason": reason}

    def change_link(self, unlink: bool):
        with _LINK_LOCK:
            link = self.default
            if unlink:
                if not link.is_symlink():
                    raise ValueError("Only a symbolic link can be unlinked")
                link.unlink()
                return
            status = self.link_status()
            if not status["can_link"]:
                raise ValueError(status["conflict_reason"])
            self.directory.mkdir(parents=True, exist_ok=True)
            if link.is_symlink():
                with tempfile.TemporaryDirectory(dir=link.parent) as tmp:
                    new = Path(tmp) / "models"
                    new.symlink_to(self.directory, target_is_directory=True)
                    new.replace(link)
            else:
                link.symlink_to(self.directory, target_is_directory=True)


def custom_model_env(extra_env: dict | None = None) -> dict:
    env = dict(extra_env or {})
    models = ModelPaths()
    if models.root or models.overrides:
        assets = DL.by_id()
        for key, name in (("ANIMA_DIT", "anima_dit"), ("ANIMA_TEXT_ENCODER", "anima_te"),
                          ("ANIMA_VAE", "anima_vae"), ("ANIMA_VOCAB_PACK", "vocab_pack")):
            if name not in assets:
                continue
            dest = models.resolve(assets[name])
            if dest.is_custom:
                file = dest.file(Path(dest.asset.files[0]).name)
                env.setdefault(key, str(file.with_suffix("") if name == "vocab_pack" else file))
    return env


def apply_anima_paths(snapshot: dict, env: dict) -> None:
    """CONFIG_FILE consumers use flat TOML paths before consulting env defaults."""
    for key, name in (("pretrained_model_name_or_path", "ANIMA_DIT"), ("qwen3", "ANIMA_TEXT_ENCODER"),
                      ("vae", "ANIMA_VAE"), ("vocab_pack", "ANIMA_VOCAB_PACK")):
        if name in env:
            snapshot[key] = env[name]


def apply_moss_custom_paths(values: dict) -> dict:
    models = ModelPaths()
    if not models.root and not models.overrides:
        return values
    result = dict(values)
    assets = DL.by_id()
    variant = values.get("model") or "base"
    if not result.get("model_dir"):
        base = assets.get(f"moss_{variant}_root")
        if base and base.id in models.overrides:
            result["model_dir"] = str(models.resolve(base).asset.dest.parent)
        elif models.root:
            result["model_dir"] = str(models.directory / DL.MOSS_DIR)
    precision = values.get("text_encoder") or "int8"
    for key, name in (("te_file", f"moss_te_{precision}"), ("int8_file", "moss_dit_int8")):
        if name == "moss_dit_int8" and result.get("dit"):
            continue
        if name in assets and not result.get(key):
            dest = models.resolve(assets[name])
            if dest.is_custom:
                result[key] = str(dest.file(next(n for n in dest.asset.files if n.endswith(".safetensors"))))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--download", nargs="+", required=True)
    models = ModelPaths()
    for asset in DL.resolve(parser.parse_args().download):
        models.resolve(asset).download()
