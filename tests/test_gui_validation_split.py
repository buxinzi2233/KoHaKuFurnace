"""A zero validation count must survive a form save even with use_valid set."""

import pytest
from aiohttp.test_utils import TestClient, TestServer

from gui.core import config_io as cio
from gui.web.app import create_app


@pytest.mark.asyncio
@pytest.mark.parametrize("count", [0, 5])
async def test_save_validation_count(monkeypatch, count):
    base = cio._load_base()
    base["datasets"] = [{"validation_split_num": 16}]
    monkeypatch.setattr(cio, "_load_base", lambda: base)
    saved = {}
    monkeypatch.setattr(cio, "_save", lambda path, doc: saved.update(doc))
    values = {"use_valid": True, "validation_split_num": count}
    async with TestClient(TestServer(create_app())) as client:
        resp = await client.post("/api/anima/config/lora/save", json={"values": values})
        assert resp.status == 200
    assert saved["datasets"][0]["validation_split_num"] == count
    assert cio._variant_validation_override(saved) == (count > 0)
