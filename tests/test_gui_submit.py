"""``gui.core.submit`` (the Qt-free submit plan)."""

from __future__ import annotations

import subprocess
import sys

import pytest

from gui.core import submit


def test_submit_plan_imports_without_qt():
    code = (
        "import sys, gui.core.submit\n"
        "assert not any(m.startswith('PySide6') for m in sys.modules)\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True)


@pytest.mark.parametrize(
    "raw, expected",
    [
        (" a\\b/ ", "a/b"),
        ("x/*", "x"),
        ("bad/../x", None),
        ("a*b", None),
    ],
)
def test_normalize_path_scope(raw, expected):
    assert submit.normalize_path_scope(raw) == expected


@pytest.mark.core
def test_scoped_paths_appends_scope_once():
    merged = {
        "path_scope": "g1",
        "output_dir": "out/ckpt",
        "lora_cache_dir": "post_image_dataset/lora/g1",
        "variant": {"family": "lora"},
    }
    out = submit.scoped_paths(merged)
    assert out["output_dir"] == "out/ckpt/g1"
    assert out["lora_cache_dir"] == "post_image_dataset/lora/g1"
    assert out["source_image_dir"] == "image_dataset/g1"
    assert "path_scope" not in out and "variant" not in out
    assert merged["output_dir"] == "out/ckpt"  # input untouched


def test_chain_spec_and_env():
    assert submit.chain_train_spec("lora", "low_vram") == {
        "method": "lora",
        "preset": "low_vram",
        "methods_subdir": "gui-methods",
    }
    env = submit.preprocess_env("lora", "default", {"PRESET": "x", "A": "1"})
    assert env == {
        "METHOD": "lora",
        "METHODS_SUBDIR": "gui-methods",
        "PRESET": "x",
        "A": "1",
    }
