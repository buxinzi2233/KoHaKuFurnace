"""Preprocess-only settings must stay out of daemon training snapshots."""

import pytest

from gui.core import submit
from gui.tabs.preprocess.knobs import PREPROCESS_ONLY_KEYS


@pytest.mark.core
def test_snapshot_drops_preprocess_only_keys():
    # Live tag dropout would invalidate the cached text encoder outputs.
    merged = {"caption_dropout_rate": 0.1, "caption_tag_dropout_rate": 0.2}
    snapshot = submit.training_snapshot("lora", merged, {"caption_tag_randomize_rate": 0.3})
    assert "caption_tag_randomize_rate" not in snapshot
    assert not PREPROCESS_ONLY_KEYS.intersection(snapshot)
    assert snapshot["caption_dropout_rate"] == 0.1


@pytest.mark.core
def test_preprocess_queue_snapshot_keeps_scoped_source_separate_from_train_snapshot():
    merged = {"source_image_dir": "image_dataset", "path_scope": "scope1"}
    preprocess_snapshot = submit.preprocess_snapshot(merged, {})
    train_snapshot = submit.training_snapshot("lora", merged, {})
    chain_spec = submit.chain_train_spec("lora", "default", config_snapshot=train_snapshot)

    assert preprocess_snapshot["source_image_dir"] == "image_dataset/scope1"
    assert (
        preprocess_snapshot["resized_image_dir"] == "post_image_dataset/resized/scope1"
    )
    assert preprocess_snapshot["lora_cache_dir"] == "post_image_dataset/lora/scope1"

    assert "source_image_dir" not in train_snapshot
    leaked = PREPROCESS_ONLY_KEYS & train_snapshot.keys()
    assert not leaked, f"preprocess-only keys leaked into training snapshot: {leaked}"
    assert chain_spec["config_snapshot"] == train_snapshot
