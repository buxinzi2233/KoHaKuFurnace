"""Anima LoRA — Web GUI package (Kohaku Gems frontend + aiohttp API bridge).

Subpackages:
- ``core``: Qt-free paths, TOML config merge/validation, discovery, submit plans,
  checkpoint/cache/adapter probes, custom kernels, anime_tools panel, debug report.
- ``web``: ``aiohttp`` REST + SSE server bridging ``gui.core``, ``library`` and
  ``anima_daemon`` to the Vue 3 Kohaku Gems SPA.
- ``jobs``: daemon client (``daemon``) and structured progress parsers (``progress``).
- ``i18n`` / ``explanations``: multi-language dictionaries and per-field HTML guides.
- ``moss``: Qt-free MOSS-Image form plans, recipes and i2i metadata.
"""

from __future__ import annotations

import importlib

_EXPORTS: dict[str, tuple[str, ...]] = {
    "gui.core.paths": (
        "CONFIGS_DIR",
        "CUSTOM_DIR",
        "CUSTOM_VARIANTS_DIR",
        "DEFAULT_THEME_COLOR",
        "GUI_METHODS_DIR",
        "GUI_SETTINGS_FILE",
        "IMAGE_EXTS",
        "METHODS_DIR",
        "PRESETS_FILE",
        "ROOT",
        "get_setting",
        "set_setting",
    ),
    "gui.core.config_io": (
        "_BASIC",
        "_GROUPS",
        "_K2G",
        "_SKIP",
        "_VIRTUAL_KEYS",
        "_builtin_variants_by_family",
        "_dataset_lint_sources",
        "_load",
        "_load_all_presets",
        "_load_base",
        "_read_variant_metadata",
        "_save",
        "custom_preset_path",
        "custom_variant_path",
        "dataset_cache_root",
        "default_lora_cache_dir",
        "default_mask_dir",
        "default_resized_dir",
        "is_basic_field",
        "is_custom_preset",
        "is_custom_variant",
        "lint_variant_configs",
        "list_gui_variants",
        "list_hardware_presets",
        "list_methods",
        "list_presets",
        "merged_gui_variant_preset",
        "merged_method_preset",
        "remove_unknown_dataset_keys",
        "variant_metadata",
        "variant_path",
    ),
    "gui.core.probes": (
        "count_preprocess_caches",
        "find_resumable_checkpoint",
        "guidebook_path",
        "mcp_snippets",
        "scan_adapter",
        "wipe_resumable_checkpoint",
    ),
    "gui.core.discovery": (
        "_adapter_dirs",
        "_imgs",
        "_safetensors_in",
    ),
    "gui.core.validation": (
        "_base_folder_repeats",
        "apply_folder_repeats_choice",
        "apply_validation_choice",
    ),
}

_ORIGIN = {name: mod for mod, names in _EXPORTS.items() for name in names}

__all__ = [*_ORIGIN, "main"]


def __getattr__(name: str):
    mod = _ORIGIN.get(name)
    if mod is None:
        raise AttributeError(f"module 'gui' has no attribute {name!r}")
    value = getattr(importlib.import_module(mod), name)
    globals()[name] = value
    return value


def main(argv: list[str] | None = None):
    from gui.web.cli import main as _main

    _main(argv)
