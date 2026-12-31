"""Hardware presets shared by the web forms and queue submissions."""

from __future__ import annotations

import json
import re
from threading import Lock

from gui.core import config_io, paths

_LINES = ("anima", "moss", "qwen")

MOSS_DEFAULT = "moss_int8_16gb"
_INT8 = {"int8": "stream", "stream": "fp32", "text_encoder": "int8", "blocks_to_swap": 0, "grad_checkpointing": True}
_MOSS = {
    MOSS_DEFAULT: ("Default int8 (12–16 GB)", _INT8),
    "moss_low_vram": ("Low VRAM int8 + Swap (8–10 GB)", {**_INT8, "blocks_to_swap": 20, "act_offload_blocks": 16}),
    "moss_bf16_24gb": ("Full bf16 (24 GB+)", {"int8": "off", "stream": "bf16", "text_encoder": "bf16", "blocks_to_swap": 0, "grad_checkpointing": False}),
}

QWEN_DEFAULT = "qwen_auto"
_QWEN = {
    QWEN_DEFAULT: (
        "Auto swap (Recommended)",
        {"blocks_to_swap": None, "te_blocks_to_swap": None, "grad_checkpointing": True, "compile": True, "compile_seq": "dynamic"},
    ),
    "qwen_low_vram": (
        "Low VRAM Swap (12–16 GB)",
        {"blocks_to_swap": 12, "te_blocks_to_swap": 12, "grad_checkpointing": True, "compile": True, "compile_seq": "dynamic"},
    ),
    "qwen_24gb": (
        "High VRAM (24 GB+)",
        {"blocks_to_swap": 0, "te_blocks_to_swap": 0, "grad_checkpointing": True, "compile": True, "compile_seq": "dynamic"},
    ),
}
_LOCK = Lock()


def _file():
    return paths.GUI_SETTINGS_FILE.with_name("user_presets.json")


def _read() -> dict:
    try:
        data = json.loads(_file().read_text(encoding="utf-8"))
    except FileNotFoundError:
        data = {}
    if not isinstance(data, dict) or not all(isinstance(data.get(line, {}), dict) for line in _LINES):
        raise ValueError("Invalid user_presets.json")
    return {line: data.get(line, {}) for line in _LINES}


def anima_custom() -> dict:
    return _read()["anima"]


def catalog() -> dict:
    custom = _read()
    sections = config_io._load(paths.PRESETS_FILE)
    anima = [
        {"id": name, "label": meta.get("label") or name, "description": meta.get("description", ""),
             "values": {k: v for k, v in sections.get(name, {}).items() if k != "gui"}, "builtin": True}
        for name, meta in config_io.list_hardware_presets()
    ]
    moss = [{"id": k, "label": label, "description": "", "values": values, "builtin": True} for k, (label, values) in _MOSS.items()]
    qwen = [{"id": k, "label": label, "description": "", "values": values, "builtin": True} for k, (label, values) in _QWEN.items()]
    return {
        "anima": [*anima, *custom["anima"].values()],
        "moss": [*moss, *custom["moss"].values()],
        "qwen": [*qwen, *custom["qwen"].values()],
    }


def update(line: str, preset_id: str | None, body: dict | None = None) -> dict | None:
    """Upsert a preset, or delete it when no body is supplied."""
    if line not in _LINES:
        raise ValueError("Expected anima, moss, or qwen")
    if body is not None:
        label = body.get("label")
        description = body.get("description", "")
        if not isinstance(label, str) or not label.strip() or not isinstance(description, str):
            raise ValueError("A non-empty label and string description are required")
        if not isinstance(body.get("values"), dict):
            raise ValueError("values must be an object")
        if preset_id is None:
            preset_id = re.sub(r"[^\w]+", "_", label.lower()).strip("_")[:64] or "custom"
    if not isinstance(preset_id, str) or not re.fullmatch(r"[\w-]{1,64}", preset_id):
        raise ValueError("Invalid preset ID")
    builtins = _MOSS if line == "moss" else _QWEN if line == "qwen" else config_io._load_all_presets()
    if preset_id in builtins:
        raise ValueError("Built-in presets are read-only")
    with _LOCK:
        data = _read()
        row = None
        if body is None:
            del data[line][preset_id]
        else:
            row = {"id": preset_id, "label": label.strip(), "description": description, "values": body["values"], "builtin": False}
            data[line][preset_id] = row
        path = _file()
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        tmp.replace(path)
        return row
