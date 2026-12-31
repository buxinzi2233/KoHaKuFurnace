"""Automated tests for the Kohaku Gems aiohttp Web API bridge (gui/web/)."""

from __future__ import annotations

import json
import subprocess
import sys
from inspect import signature
from unittest.mock import Mock

import pytest
from aiohttp.test_utils import TestClient, TestServer
from PIL import Image

from gui.core import config_io as cio
from gui.core import paths
from gui.core.paths import ROOT
from gui.jobs import daemon as jobs
from gui.moss import plans as moss_plans
from gui.web.app import TB_MANAGER_KEY, create_app
from gui.web.routes import anima, curation, daemon, moss, services, system, toolkits


def test_web_gui_imports_no_torch_or_pyside6():
    """Importing gui and gui.web.app must never drag in torch or PySide6."""
    code = (
        "import sys, gui, gui.web.app, gui.tabs.preprocess.stage_form; "
        "assert 'torch' not in sys.modules, 'torch imported'; "
        "assert not any(m.startswith('PySide6') for m in sys.modules), 'PySide6 imported'"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=ROOT, check=False, capture_output=True, text=True)
    assert res.returncode == 0, res.stderr


@pytest.mark.asyncio
async def test_core_get_endpoints_and_offline_models(monkeypatch):
    monkeypatch.setattr(jobs, "is_running", lambda: False)
    monkeypatch.setattr(services.atp, "find_running", lambda _: None)
    models_existed_before = (ROOT / "models").exists()
    app = create_app()
    async with TestClient(TestServer(app)) as cli:
        for ep in (
            "/api/health",
            "/api/gpu",
            "/api/settings",
            "/api/i18n?lang=cn",
            "/api/guidebook?mode=anima&lang=cn",
            "/api/guidebook?mode=moss&lang=cn",
            "/api/mcp",
            "/api/anima/variants",
            "/api/anima/config/lora",
            "/api/anima/test/state",
            "/api/preprocess/state",
            "/api/toolkits/merge/scan",
            "/api/toolkits/sectioned/turbo",
            "/api/toolkits/sectioned/soup",
            "/api/moss/t2i/state",
            "/api/moss/i2i/state",
            "/api/qwen/state",
            "/api/daemon/status",
            "/api/models?lang=cn",
            "/api/kernels",
            "/api/anime-tools/status",
            "/api/tensorboard/status",
            "/api/samples",
        ):
            r = await cli.get(ep)
            data = await r.json()
            assert r.status == 200 and data.get("ok") is True, f"{ep}: {data}"

        # Download must refuse without explicit confirm=true
        r_dl = await cli.post("/api/models/download", json={"target": "anima"})
        assert r_dl.status == 400

    # Strictly offline: /api/models must never create models/ or download anything
    assert (ROOT / "models").exists() == models_existed_before


@pytest.mark.asyncio
async def test_settings_roundtrip(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        r = await cli.patch(
            "/api/settings",
            json={"theme": "light", "mascots_enabled": False, "mascot_overrides": {"home": "sapphire"}},
        )
        assert r.status == 200
        d = await r.json()
        assert d["settings"]["theme"] == "light"
        assert d["settings"]["mascots_enabled"] is False
        assert d["settings"]["mascot_overrides"]["home"] == "sapphire"


@pytest.mark.asyncio
async def test_variant_clone_toml_validation_and_delete(monkeypatch, tmp_path):
    monkeypatch.setattr(anima, "ROOT", tmp_path)
    monkeypatch.setattr(cio, "GUI_METHODS_DIR", tmp_path)
    for module in (anima, cio):
        monkeypatch.setattr(module, "CUSTOM_VARIANTS_DIR", tmp_path / "custom")
    (tmp_path / "lora.toml").write_text('[variant]\nfamily = "lora"\n')
    app = create_app()
    name = "pytest_tmp_kohaku_var"
    full_name = f"custom/{name}"
    async with TestClient(TestServer(app)) as cli:
        try:
            r_clone = await cli.post(
                "/api/anima/variants/clone",
                json={"source": "lora", "name": name, "label": "PyTest Temp"},
            )
            assert r_clone.status == 200
            assert (await r_clone.json())["name"] == full_name

            # Invalid TOML must return 400
            r_bad = await cli.post(
                f"/api/anima/config/{full_name}/toml",
                json={"raw_toml": "broken = [unterminated"},
            )
            assert r_bad.status == 400

            # Built-in variant deletion must be blocked
            r_builtin = await cli.delete("/api/anima/variants/lora")
            assert r_builtin.status == 400
        finally:
            await cli.delete(f"/api/anima/variants/{full_name}")


def test_moss_teacher_cache_needed():
    assert moss_plans.teacher_cache_needed({"distill": "off"}) is False
    assert moss_plans.teacher_cache_needed({"distill": "base"}, {"out": "/nonexistent_dir_xyz"}) is True


@pytest.mark.asyncio
async def test_moss_recipe_and_media_traversal_guard(tmp_path, submit):
    app = create_app()
    cache = {"out": str(tmp_path), "text_encoder": "fp8"}
    train = {"cache": str(tmp_path), "distill": "base"}
    async with TestClient(TestServer(app)) as cli:
        for recipe, needed in (("lora", False), ("selfdistill", True)):
            body = {"recipe": recipe, "train": {"distill": "off"} if needed else train, "cache": cache}
            response = await cli.post("/api/moss/t2i/recipe", json=body)
            data = await response.json()
            assert response.status == 200 and data["patch"].get("distill") is not None
            assert data["teacher_cache_needed"] is needed

        response = await cli.post("/api/moss/t2i/run", json={"action": "train", "train": train, "cache": cache})
        assert response.status == 200
        assert [j["label"] for j in (await response.json())["jobs"]] == ["moss-teacher-cache", "moss-train"]
        argv = submit.call_args_list[0].kwargs["argv"]
        assert argv[argv.index("--text_encoder") + 1] == "fp8"

        # Traversal outside repo root must be rejected
        r_trav = await cli.get("/api/media?path=../../etc/passwd")
        assert r_trav.status == 403


@pytest.mark.asyncio
async def test_failed_job_status_tail_and_metrics(tmp_path, monkeypatch):
    job = {"id": "j", "state": "error"}
    monkeypatch.setattr(jobs, "is_running", lambda: True)
    monkeypatch.setattr(jobs, "active_job_id", lambda: None)
    monkeypatch.setattr(jobs, "queue_snapshot_passive", lambda: ([job], True))
    monkeypatch.setattr(jobs, "_read_job_record", lambda _: job)
    monkeypatch.setattr(jobs, "stdout_path", lambda _: str(tmp_path / "stdout.log"))
    monkeypatch.setattr(jobs, "progress_path", lambda _: str(tmp_path / "progress.jsonl"))
    error = "RuntimeError: tail"
    (tmp_path / "stdout.log").write_text("old\n" + "some text\n" * 15000 + error)
    rows = [json.dumps({"global_step": i, "loss": i / 10}) for i in range(601)]
    (tmp_path / "progress.jsonl").write_text("{}\n" + "\n".join(rows) + "\n{")
    async with TestClient(TestServer(create_app())) as cli:
        status = await (await cli.get("/api/daemon/status")).json()
        assert status["paused"] is True and status["jobs"][0]["error_summary"] == error
        url = "/api/daemon/jobs/j"
        assert (await (await cli.get(url)).json())["job"]["error_summary"] == error
        points = (await (await cli.get(url + "/metrics")).json())["points"]
        assert len(points) == 300 and (points[0]["step"], points[-1]["step"]) == (0, 600)
        logs = await (await cli.get(url + "/logs")).text()
        assert logs.startswith("retry: 3000\n\n") and "old" not in logs
        assert logs.index(error) < logs.index("event: done")
        send = Mock(return_value={"job_id": "j"})
        monkeypatch.setattr(daemon.DaemonClient, "_request", send)
        for action in ("pause", "resume"):
            assert (await cli.post(f"{url}/{action}")).status == 200
            assert send.call_args.args[:2] == ("POST", f"/jobs/j/{action}")
        assert (await cli.post(f"{url}/pause", json={"release_model": True})).status == 200
        send.assert_called_with("POST", "/jobs/j/pause", {"release_model": True})


@pytest.mark.asyncio
async def test_status_poll_shared_until_last_unsubscribe(monkeypatch):
    poll = Mock(return_value={"ok": True})
    monkeypatch.setattr(daemon, "_gather_status", poll)
    hub = create_app()[daemon._STATUS_HUB]
    a, b = hub.subscribe(), hub.subscribe()
    assert await a.get() == await b.get()
    poll.assert_called_once()
    hub.unsubscribe(a)
    assert hub.task is not None
    hub.unsubscribe(b)
    assert hub.task is None


@pytest.fixture
def submit(monkeypatch):
    reply = {"job_id": "j1", "state": "queued"}
    submit = Mock(spec=jobs.submit_command, return_value=reply)
    train = Mock(spec=jobs.submit_training, return_value=reply)
    signatures = (signature(jobs.submit_command), signature(jobs.submit_training))
    monkeypatch.setattr(jobs, "submit_command", submit)
    monkeypatch.setattr(jobs, "submit_training", train)
    yield submit
    for mock, sig in zip((submit, train), signatures, strict=True):
        for call in mock.call_args_list:
            sig.bind(*call.args, **call.kwargs)


async def _post_job(cli, path, body):
    response = await cli.post(path, json=body)
    data = await response.json()
    assert response.status == 200 and data["ok"], data
    assert [job["job_id"] for job in data.get("jobs", [data])] == ["j1"]


@pytest.mark.asyncio
async def test_training_and_service_submissions(submit, monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        await _post_job(cli, "/api/anima/train", {"variant": "lora"})
        jobs.submit_training.assert_called_once()
        await _post_job(cli, "/api/anima/train", {"variant": "lora", "chain_preprocess": True})
        assert submit.call_args.kwargs["extra_env"]["METHOD"] == "lora"
        await _post_job(cli, "/api/moss/t2i/run", {"action": "cache"})
        await _post_job(cli, "/api/moss/i2i/run", {"action": "stage", "task": "colorize"})
        assert submit.call_args.kwargs["extra_env"] == {"TASK": "colorize"}
        await _post_job(cli, "/api/models/download", {"confirm": True, "target": "anima"})
        await _post_job(cli, "/api/kernels/install", {"confirm": True, "stack": "sm120"})
        assert submit.call_args.kwargs["extra_env"] == {"ANIMA_TORCH": "sm120"}


@pytest.mark.asyncio
async def test_toolkit_arguments(submit):
    cases = [
        ({"mode": "to_dit", "adapter": "dir", "dit": "d"}, "--dit d --adapter_dir dir --out o --multiplier 1.0"),
        ({"mode": "to_dit", "adapter": "a.safetensors", "dit": "d", "dtype": "bf16", "allow_partial": True},
         "--dit d --adapter a.safetensors --out o --multiplier 1.0 --dtype bf16 --allow-partial"),
        ({"mode": "merge_loras", "inputs": [{"path": "a", "weight": 0}, {"path": "b", "weight": 2}],
              "rank": 8, "normalize": "off", "adaln": "sum", "analyze": True},
         "a b --out o --weights 0,2 --normalize off --adaln sum --analyze"),
        ({"mode": "extract_delta", "base_dit": "a", "tuned_dit": "b", "include_adaln": True,
              "include_final": True, "save_dtype": "float16"},
         "--base a --tuned b --out o --rank 32 --include_adaln --include_final --save_dtype float16"),
    ]
    async with TestClient(TestServer(create_app())) as cli:
        for body, expected in cases:
            await _post_job(cli, "/api/toolkits/merge/run", {**body, "output": "o"})
            assert submit.call_args.kwargs["argv"][2:] == expected.split()
        soup = {"path_pattern": "p", "name": "n", "resume": True, "dry_run": True, "no_uncond": True, "ft_args": "--x 2"}
        await _post_job(cli, "/api/toolkits/soup/run", soup)
        expected = "--path_pattern p --name n --no_uncond --resume --dry_run --x 2"
        assert submit.call_args.kwargs["argv"][3:] == expected.split()
        await _post_job(cli, "/api/toolkits/turbo/run", {})


@pytest.mark.asyncio
async def test_lora_form_roundtrip(monkeypatch):
    saved = {}
    monkeypatch.setattr(cio, "_save", lambda path, doc: saved.update(doc))
    async with TestClient(TestServer(create_app())) as cli:
        url = "/api/anima/config/lora"
        data = await (await cli.get(url)).json()
        for group in ("basic_groups", "advanced_groups"):
            assert all(cio._SKIP.isdisjoint(fields) for fields in data[group].values())
        assert data["field_order"] == anima.vf.FIELD_ORDER
        body = {"values": {**data["merged"], "target_res": 123}, "preset": data["preset"]}
        assert (await cli.post(url + "/save", json=body)).status == 200
        assert saved == cio._load(cio.variant_path("lora"))


def test_nullable_moss_fields():
    cls = moss.mr.TrainRequest
    alpha = next(f for f in moss._request_schema(cls) if f["name"] == "alpha")
    assert alpha["nullable"] and alpha["type"] == "float"
    req = moss._coerce_for_cls(cls, {"alpha": "", "mod_alpha": None, "region_weight_end": "0.5"})
    assert req.alpha is req.mod_alpha is None and req.region_weight_end == 0.5


@pytest.mark.asyncio
async def test_stage_save_and_run(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        url = "/api/preprocess/"
        data = await (await cli.get(url + "state")).json()
        assert [s["id"] for s in data["stages"]] == ["resize", "correct"]
        stages = {"resize": {"target_res": [768]}}
        body = {"values": data["values"], "stages": stages}
        assert (await cli.post(url + "save", json=body)).status == 200
        state = await (await cli.get(url + "state")).json()
        assert state["stage_values"]["resize"]["target_res"] == [768]
        for reconcile in (True, False):
            await _post_job(cli, url + "run", {**body, "reconcile": reconcile, "delete": True})
            args = submit.call_args.kwargs
            assert json.loads(args["extra_env"]["PREPROCESS_STAGES_JSON"]) == stages
            assert ("--delete" in args["argv"]) == reconcile


@pytest.mark.asyncio
async def test_service_startup(monkeypatch, tmp_path):
    spawn = Mock()
    monkeypatch.setattr(subprocess, "Popen", spawn)
    monkeypatch.setattr(services.importlib.util, "find_spec", lambda _: True)
    for app, flag in [(create_app(), "--host=127.0.0.1"), (create_app(host="::"), "--bind_all")]:
        app[TB_MANAGER_KEY].start("logs")
        assert flag in spawn.call_args.args[0]
    panel = services.atp
    log = tmp_path / "panel.log"
    log.write_text("anime_tools GUI → http://old\n")
    monkeypatch.setattr(panel, "log_path", lambda _: log)
    monkeypatch.setattr(panel, "find_running", lambda _: None)
    monkeypatch.setattr(panel, "launch", lambda _: log.write_text(log.read_text() + "anime_tools GUI → http://new\n"))
    async with TestClient(TestServer(create_app())) as cli:
        assert (await (await cli.post("/api/anime-tools/start")).json())["url"] == "http://new"


@pytest.mark.asyncio
async def test_localization_and_guidebook(monkeypatch, tmp_path):
    fields = {"en": {"help": "base", "choices": {"a": "A", "b": "B"}}, "cn": {"label": "中文", "choices": {"b": "乙"}}}
    monkeypatch.setattr(system, "_read_stage_fields", lambda lang: {"test": fields[lang]})
    monkeypatch.setattr(system, "ROOT", tmp_path)
    book = tmp_path / "docs/web-guide/en/architecture.md"
    book.parent.mkdir(parents=True)
    book.write_text("Architecture")
    async with TestClient(TestServer(create_app())) as cli:
        data = await (await cli.get("/api/i18n?lang=cn")).json()
        assert data["moss_strings"] and data["moss_fields"] and data["moss_fields_generate"]
        assert data["qwen_strings"] and data["qwen_fields"] and data["qwen_fields_generate"]
        assert data["stage_fields"]["test"] == {"help": "base", "label": "中文", "choices": {"a": "A", "b": "乙"}}
        guide = await (await cli.get("/api/guidebook?mode=architecture&lang=cn")).json()
        assert guide["source"] == "web-guide" and guide["markdown"] == "Architecture"


@pytest.mark.asyncio
async def test_missing_models(monkeypatch, tmp_path, submit):
    dl = services.DL
    rows = tuple(dl.Asset(k, k, "test", (f"remote/{k}",), "", pack="anima", dest=tmp_path) for k in "abc")
    monkeypatch.setattr(dl, "full_catalog", lambda: rows)
    monkeypatch.setattr(dl, "models_dir", lambda: tmp_path)
    monkeypatch.setenv("HF_TOKEN", "test")
    (tmp_path / "a").write_bytes(b"abc")
    async with TestClient(TestServer(create_app())) as cli:
        data = await (await cli.get("/api/models")).json()
        assert "free_gb" in data["disk"] and data["hf_auth"] == {"authenticated": True, "source": "env"}
        pack = next(p for p in data["packs"] if p["id"] == "anima")
        assert pack["missing_ids"] == ["b", "c"] and pack["installed_bytes"] == 3
        assert [a["size_bytes"] for a in pack["assets"]] == [3, 0, 0]
        url = "/api/models/download"
        body = {"confirm": True, "missing_only": True, "target": "anima"}
        await _post_job(cli, url, body)
        assert submit.call_args.kwargs["argv"][2:] == ["download-model", "b", "c"]
        for key in "bc":
            (tmp_path / key).touch()
        assert (await (await cli.post(url, json=body)).json())["already_installed"]
        submit.assert_called_once()


@pytest.mark.asyncio
async def test_native_curation(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(curation, "ROOT", tmp_path)
    monkeypatch.setenv("ANIME_TOOLS_HOME", str(tmp_path))
    monkeypatch.setattr(curation, "_external_url", lambda: None)
    src = tmp_path / "images"
    src.mkdir()
    Image.new("RGB", (32, 24)).save(src / "one.png")
    (src / "one.txt").write_text("blue eyes")
    url, rel = "/api/curation/", {"rel": "one.png"}
    async with TestClient(TestServer(create_app())) as cli:
        assert (await cli.post(url + "roots", json={"src": "../"})).status == 400
        state = await (await cli.post(url + "roots", json={"src": "images"})).json()
        assert len(state["stages"]) == 11 and state["summary"]["captioned"] == 1
        page = await (await cli.get(url + "items?q=one&filter=captioned&limit=300")).json()
        assert page["limit"] == 200 and page["items"][0]["caption_preview"] == "blue eyes"
        assert (await cli.get(url + "thumb", params=rel)).content_type == "image/webp"
        assert (await cli.get(url + "thumb?rel=../one.png")).status == 400
        saved = await (await cli.post(url + "caption", json={**rel, "text": "red eyes"})).json()
        assert saved["detail"]["kind"] == "master" and (src / "one.txt").read_text() == "blue eyes"
        item = await (await cli.get(url + "item", params=rel)).json()
        assert item["parsed"]["flat_tags"] == ["red eyes"] and not item["has_mask"]
        assert (await cli.post(url + "exclude", json={**rel, "excluded": True})).status == 200
        assert (await (await cli.get(url + "state")).json())["summary"]["excluded"] == 1
        await _post_job(cli, url + "stage/run", {"stage_id": "resize"})
        args = submit.call_args.kwargs
        assert args["argv"][:3] == [sys.executable, "-m", "anime_tools.stages.cli.resize_images"]
        assert "images" in args["argv"] and args["extra_env"]["ANIME_TOOLS_HOME"] == str(tmp_path)


@pytest.mark.asyncio
async def test_anima_tasks(monkeypatch, tmp_path, submit):
    url = "/api/anima/easycontrol/tasks/colorize"
    async with TestClient(TestServer(create_app())) as cli:
        data = await (await cli.get("/api/anima/variants")).json()
        assert len(data["recipes"]) == 6 and len(data["easycontrol_tasks"]) == 8
        assert {"default", "low_vram", "half", "quarter", "tenth", "graft", "debug"} <= {
            p["name"] for p in data["all_preset_details"]
        }
        task = await (await cli.get(url)).json()
        assert task["sections"] and task["raw_toml"]
        await _post_job(cli, url + "/train", {})
        assert submit.call_args.kwargs["extra_env"] == {"EASYADAPTER": "colorize"}
        for module in (anima, toolkits):
            monkeypatch.setattr(module, "ROOT", tmp_path)
        path = tmp_path / task["path"]
        path.parent.mkdir(parents=True)
        path.write_text(task["raw_toml"])
        assert (await cli.post(url + "/save", json={"raw_toml": "["})).status == 400
        assert (await cli.post(url + "/save", json={"sections": task["sections"]})).status == 200
        assert path.read_text() == task["raw_toml"]


@pytest.mark.asyncio
async def test_system_telemetry(monkeypatch, tmp_path):
    from unittest.mock import AsyncMock

    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    for key in ("_HOST_CACHE", "_GPU_CACHE"):
        monkeypatch.setattr(system, key, {"data": None, "ts": 0})
    line = b"35, 12, 4096, 8192, 56, 78.5, [N/A], 1050, [Not Supported], GPU, Mobile\n"
    proc = Mock(returncode=0, communicate=AsyncMock(return_value=(line, b"")))
    spawn = AsyncMock(return_value=proc)
    monkeypatch.setattr(system.asyncio, "create_subprocess_exec", spawn)
    monkeypatch.setattr(system.psutil, "cpu_freq", Mock(side_effect=NotImplementedError))
    async with TestClient(TestServer(create_app())) as cli:
        data = await (await cli.get("/api/system/telemetry")).json()
        assert data["ok"] and data["cpu"]["freq_mhz"] is None
        assert 0 <= data["cpu"]["pct"] <= 100
        assert data["memory"]["total_gb"] > 0 and "swap_pct" in data["memory"]
        assert data["disks"]["workspace"]["total_gb"] > 0
        assert isinstance(data["disks"]["models"]["same_mount"], bool)
        assert data["summary"]["total_assets"] >= data["summary"]["installed_assets"]
        gpu = data["gpus"][0]
        assert gpu["name"] == "GPU, Mobile" and gpu["vram_pct"] == 50
        assert gpu["power_limit_w"] is gpu["fan_pct"] is None
        assert (gpu["mem_util_pct"], gpu["clock_gr_mhz"], gpu["power_draw_w"]) == (12, 1050, 78.5)
        assert (await (await cli.get("/api/gpu")).json())["gpus"] == [gpu]
        assert (await (await cli.get("/api/system/telemetry")).json()) == data
        spawn.assert_awaited_once()


@pytest.mark.asyncio
async def test_dual_presets_and_snapshot(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        url = "/api/presets"
        data = await (await cli.get(url)).json()
        assert data["anima"][0]["id"] == "default" and len(data["moss"]) == 3
        assert data["moss"][1]["values"]["act_offload_blocks"] == 16
        for bad in ({"line": "other"}, {"label": " "}, {"values": []}):
            assert (await cli.post(url, json={"line": "anima", "label": "X", "values": {}, **bad})).status == 400
        for line in ("anima", "moss"):
            builtin = data[line][0]["id"]
            values = {"gradient_checkpointing": True, "network_dim": 3, "lora_cache_dir": str(tmp_path)}
            body = {"line": line, "label": "My rig", "values": values if line == "anima" else {"rank": 7}}
            assert (await cli.post(url, json={**body, "id": builtin})).status == 400
            assert (await cli.delete(f"{url}/{line}/{builtin}")).status == 400
            added = await (await cli.post(url, json=body)).json()
            assert added["preset"]["id"] == "my_rig" and not added["preset"]["builtin"]
            assert added["preset"] in (await (await cli.get(url)).json())[line]
        cfg = await (await cli.get("/api/anima/config/lora?preset=my_rig")).json()
        assert cfg["merged"]["gradient_checkpointing"] is True
        assert cfg["origins"]["gradient_checkpointing"] == "preset"
        assert cfg["merged"]["network_dim"] == 32 and cfg["origins"]["network_dim"] == "method"
        check = await (await cli.post("/api/anima/preflight/lora", json={"preset": "my_rig"})).json()
        assert check["cache_dir"] == str(tmp_path)
        body = {"preset": "my_rig", "variant": "lora", "start": False, "not_before": "23:30"}
        await _post_job(cli, "/api/anima/train", body)
        args = jobs.submit_training.call_args.kwargs
        assert args["preset"] == "default" and args["config_snapshot"]["gradient_checkpointing"]
        assert args["start"] is False and args["not_before"] == "23:30"
        await cli.patch("/api/settings", json={"moss_hardware_preset": "my_rig"})
        for task in ("t2i", "i2i"):
            assert (await (await cli.get(f"/api/moss/{task}/state")).json())["hardware_preset"] == "my_rig"
        for line in ("anima", "moss"):
            assert (await cli.delete(f"{url}/{line}/my_rig")).status == 200
            assert (await cli.delete(f"{url}/{line}/my_rig")).status == 404


@pytest.mark.asyncio
async def test_custom_model_locations_and_links(monkeypatch, tmp_path, submit):
    from gui.core.model_paths import custom_model_env

    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    monkeypatch.setattr(paths, "ROOT", tmp_path)
    link = tmp_path / "models"
    monkeypatch.setattr(services.DL, "models_dir", lambda: link)
    link.mkdir()
    marker = link / "keep"
    marker.write_text("safe")
    root = tmp_path / "external"
    override = tmp_path / "special.safetensors"
    override.write_bytes(b"fake")
    async with TestClient(TestServer(create_app())) as cli:
        url = "/api/models/paths"
        for value in ("  ", "path\0x", None):
            assert (await cli.post(url, json={"models_root": value})).status == 400
        body = {"models_root": "external", "asset_paths": {"anima_dit": str(override)}}
        data = await (await cli.post(url, json=body)).json()
        assert data["effective_models_dir"] == str(root) and not root.exists()
        assert data["disk"]["total_gb"] > 0 and not data["symlink_status"]["can_link"]
        rows = {a["id"]: a for pack in data["packs"] for a in pack["assets"]}
        assert rows["anima_dit"]["location"] == str(override) and rows["anima_dit"]["size_bytes"] == 4
        assert rows["anima_vae"]["location"] == str(root / "vae")
        assert rows["anima_vae"]["default_location"] == str(link / "vae")
        assert custom_model_env({"ANIMA_DIT": "explicit"})["ANIMA_DIT"] == "explicit"
        await _post_job(cli, "/api/models/download", {"confirm": True, "target": "anima_vae"})
        assert submit.call_args.kwargs["argv"][1:] == ["-m", "gui.core.model_paths", "--download", "anima_vae"]
        await _post_job(cli, "/api/preprocess/run", {"variant": "lora"})
        args = submit.call_args.kwargs
        assert args["extra_env"]["ANIMA_DIT"] == args["config_snapshot"]["pretrained_model_name_or_path"] == str(override)
        await _post_job(cli, "/api/moss/t2i/run", {"action": "train", "train": {"int8_file": "explicit"}})
        snap = submit.call_args.kwargs["config_snapshot"]
        assert snap["model_dir"] == str(root / "moss_image") and snap["int8_file"] == "explicit"
        symlink = "/api/models/symlink"
        assert (await cli.post(symlink, json={})).status == 400
        for unlink in (False, True):
            assert (await cli.post(symlink, json={"confirm": True, "unlink": unlink})).status == 409
        assert marker.read_text() == "safe"
        link.rename(tmp_path / "original")
        linked = await (await cli.post(symlink, json={"confirm": True})).json()
        assert linked["symlink_status"]["points_to_custom"] and link.resolve() == root
        assert (await cli.post(symlink, json={"confirm": True, "unlink": True})).status == 200
        assert not link.is_symlink() and root.is_dir()
        assert (await cli.post(url, json={"models_root": "", "asset_paths": {"anima_dit": ""}})).status == 200
        assert custom_model_env() == {}


@pytest.mark.asyncio
async def test_samples_scoped_to_saved_snapshot(monkeypatch, tmp_path):
    from gui.core import probes

    monkeypatch.setattr(probes, "ROOT", tmp_path)
    for file in ("output/ckpt/sample/a_1.png", "output/ckpt/sample/b_1.png", "outputs/m/samples/1.jpg", "samples/c/2.webp"):
        path = tmp_path / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.touch()
    cfg = tmp_path / "config.snapshot.toml"
    cfg.write_text('output_dir = "output/ckpt"\noutput_name = "a"\n')
    records = {"a": {"config_file": str(cfg)}, "m": {"config_snapshot": {"output": "outputs/m.safetensors"}}}
    monkeypatch.setattr(jobs, "_read_job_record", records.get)
    async with TestClient(TestServer(create_app())) as cli:
        data = await (await cli.get("/api/samples?job_id=a&limit=1")).json()
        assert data["matched_job_folder"] == "output/ckpt/sample"
        assert [i["name"] for i in data["items"]] == ["a_1.png"]
        assert sorted(g["count"] for g in data["groups"]) == [1, 1, 2]
        for query, expected in (("job_id=m", ["1.jpg"]), ("job_id=missing", []), ("folder=samples/c", ["2.webp"])):
            data = await (await cli.get("/api/samples?" + query)).json()
            assert [i["name"] for i in data["items"]] == expected


@pytest.mark.asyncio
@pytest.mark.parametrize(("variant", "method", "per_layer"), [
    ("hydra_moe", "hydra", True),
    ("hydralora_global", "hydralora", False),
])
async def test_anima_recipe_pipeline(monkeypatch, tmp_path, submit, variant, method, per_layer):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        body = {"line": "anima", "variant": variant, "chain_preprocess": True}
        await _post_job(cli, "/api/daemon/enqueue-pipeline", body)
    args = submit.call_args.kwargs
    assert args["label"] == f"preprocess→{variant}"
    assert args["extra_env"]["ANIMA_GUI_VARIANT"] == variant
    assert args["extra_env"]["METHOD"] == "hydralora"
    assert args["config_snapshot"]["route_per_layer"] is per_layer
    chain = args["chain_train"]
    assert chain["method"] == method
    assert chain["config_snapshot"]["route_per_layer"] is per_layer


@pytest.mark.asyncio
async def test_anima_recipe_pipeline_without_preprocess(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        body = {"line": "anima", "variant": "lora_sigma_lowres", "output_name": "sigma_run"}
        await _post_job(cli, "/api/daemon/enqueue-pipeline", body)
    submit.assert_not_called()
    args = jobs.submit_training.call_args.kwargs
    assert args["method"] == "lora"
    assert args["extra_env"]["ANIMA_GUI_VARIANT"] == "lora_sigma_lowres"
    assert args["config_snapshot"]["sigma_lowres"] is True
    assert args["config_snapshot"]["output_name"] == "sigma_run"


@pytest.mark.asyncio
async def test_queue_pipelines(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    url = "/api/daemon/enqueue-pipeline"
    async with TestClient(TestServer(create_app())) as cli:
        body = {"line": "anima", "variant": "lora", "preset": "low_vram", "path_scope": "project1",
                "output_name": "run1", "chain_preprocess": True, "not_before": "23:30", "start": False}
        assert (await cli.post(url, json={**body, "not_before": "25:61"})).status == 400
        submit.assert_not_called()
        await _post_job(cli, url, body)
        args = submit.call_args.kwargs
        assert args["not_before"] == "23:30" and args["start"] is False
        assert args["config_snapshot"]["source_image_dir"].endswith("/project1")
        chain = args["chain_train"]
        assert chain["method"] == "lora" and chain["config_snapshot"]["output_name"] == "run1"
        assert chain["config_snapshot"]["output_dir"].endswith("/project1")
        job = {"id": "j1", "method": args["label"], "kind": "command", "state": "queued", "chain_train": chain,
               "captured_env": args["extra_env"], "not_before": 123, "config_snapshot": args["config_snapshot"]}
        monkeypatch.setattr(jobs, "is_running", lambda: True)
        monkeypatch.setattr(jobs, "active_job_id", lambda: None)
        monkeypatch.setattr(jobs, "queue_snapshot_passive", lambda: ([job], False))
        monkeypatch.setattr(jobs, "_read_job_record", lambda _: job)
        status = await (await cli.get("/api/daemon/status")).json()
        detail = await (await cli.get("/api/daemon/jobs/j1")).json()
        assert status["jobs"][0] == detail["job"]
        assert detail["job"]["not_before"] == 123 and detail["job"]["config_snapshot"]["path_scope"] == "project1"
        assert detail["job"]["chain_train"]["config_snapshot"]["network_dim"] == 32
        submit.reset_mock()
        body = {"line": "moss", "recipe": "lora", "preset": "moss_low_vram", "src": "images", "cache": "mc",
                "output": "result.safetensors", "chain_cache": True, "not_before": "2026-12-30 23:30", "start": False}
        res = await (await cli.post(url, json=body)).json()
        assert [j["label"] for j in res["jobs"]] == ["moss-cache", "moss-train"]
        cache, train = (c.kwargs for c in submit.call_args_list)
        assert cache["config_snapshot"]["src"] == "images" and cache["config_snapshot"]["out"] == "mc"
        assert train["config_snapshot"]["cache"] == "mc" and train["config_snapshot"]["output"] == body["output"]
        assert train["config_snapshot"]["blocks_to_swap"] == 20
        assert cache["not_before"] == train["not_before"] == body["not_before"] and not train["start"]


def test_daemon_submission_wire(monkeypatch):
    from unittest.mock import create_autospec

    client = create_autospec(daemon.DaemonClient, instance=True)
    monkeypatch.setattr(jobs, "ensure_daemon", lambda: client)
    env = {"ANIMA_DIT": "/tmp/custom"}
    jobs.submit_training(method="lora", preset="default", methods_subdir="gui-methods", extra_env=env, not_before="23:30")
    assert client.submit.call_args.kwargs["captured_env"]["ANIMA_DIT"] == env["ANIMA_DIT"]
    assert client.submit.call_args.kwargs["not_before"] == "23:30"
    jobs.submit_command(label="a", argv=[sys.executable, "tasks.py"], extra_env=env, chain_train={"method": "lora"},
                        start=False, not_before="23:30")
    args = client.submit_command.call_args.kwargs
    assert args["argv"] == ["tasks.py"] and args["start"] is False and args["not_before"] == "23:30"
    assert args["captured_env"]["ANIMA_DIT"] == args["extra_env"]["ANIMA_DIT"]


@pytest.mark.asyncio
async def test_quickstart_missing_and_english_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(system, "ROOT", tmp_path)
    url = "/api/guidebook?mode=quickstart&lang=ja"
    qwen_url = "/api/guidebook?mode=qwen&lang=ja"
    async with TestClient(TestServer(create_app())) as cli:
        assert (await cli.get(url)).status == 404
        assert (await cli.get(qwen_url)).status == 404
        book = tmp_path / "docs/web-guide/en/quickstart.md"
        book.parent.mkdir(parents=True)
        book.write_text("Welcome")
        (tmp_path / "docs/web-guide/en/qwen.md").write_text("Qwen Guide")
        data = await (await cli.get(url)).json()
        assert data["available_books"] == ["quickstart", "anima", "moss", "qwen", "architecture"]
        assert data["markdown"] == "Welcome" and data["source"] == "web-guide"
        qwen_data = await (await cli.get(qwen_url)).json()
        assert qwen_data["markdown"] == "Qwen Guide" and qwen_data["source"] == "web-guide"


@pytest.mark.asyncio
async def test_security_traversal_and_invalid_job_id_guards(tmp_path, monkeypatch, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        for bad in ("..%2Fbase", "custom/..%2F..%2Fbase"):
            assert (await cli.get(f"/api/anima/config/{bad}")).status == 400
            assert (await cli.post(f"/api/anima/config/{bad}/save", json={"values": {}})).status == 400
            assert (await cli.post(f"/api/anima/config/{bad}/toml", json={"raw_toml": "a=1"})).status == 400
            assert (await cli.delete(f"/api/anima/variants/{bad}")).status == 400
        with pytest.raises(ValueError):
            anima._validated_variant_path("../presets")
        assert (await cli.post("/api/anima/variants/clone", json={"source": "../base", "name": "ok_name"})).status == 400
        assert (await cli.post("/api/anima/checkpoint/wipe", json={"variant": "../base"})).status == 400
        assert (await cli.get("/api/daemon/jobs/bad.id")).status == 400
        assert (await cli.post("/api/daemon/jobs/bad..id/stop")).status == 400
        submit.assert_not_called()


@pytest.mark.asyncio
async def test_method_explanation_omits_qt_apply_note_and_hints_persist(monkeypatch, tmp_path):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        res = await (await cli.get("/api/explanations/method/tlora?lang=cn")).json()
        assert res["ok"] is True
        assert "Apply" not in res["html"]
        assert "tlora-8gb" not in res["html"]
        hydra = await (await cli.get("/api/explanations/method/hydralora?lang=en")).json()
        assert "Not mergeable" in hydra["html"]
        assert "Apply" not in hydra["html"]
        patched = await (await cli.patch("/api/settings", json={"show_field_hints": True})).json()
        assert patched["settings"]["show_field_hints"] is True
        reloaded = await (await cli.get("/api/settings")).json()
        assert reloaded["settings"]["show_field_hints"] is True


@pytest.mark.asyncio
async def test_moss_i2i_run_includes_schedule_and_snapshot(submit):
    async with TestClient(TestServer(create_app())) as cli:
        res = await cli.post(
            "/api/moss/i2i/run",
            json={
                "task": "colorize",
                "action": "train",
                "train": {"cache": "c", "output": "o.safetensors", "epochs": 2},
                "start": False,
                "not_before": "23:30",
            },
        )
        assert res.status == 200
        kw = submit.call_args.kwargs
        assert kw["start"] is False
        assert kw["not_before"] == "23:30"
        assert kw["config_snapshot"]["task"] == "colorize"
        bad = await cli.post("/api/moss/i2i/run", json={"task": "colorize", "action": "train", "not_before": "99:99"})
        assert bad.status == 400


@pytest.mark.asyncio
async def test_qwen_line_and_anima_test_parity(monkeypatch, tmp_path, submit):
    monkeypatch.setattr(paths, "GUI_SETTINGS_FILE", tmp_path / "settings.json")
    async with TestClient(TestServer(create_app())) as cli:
        # 3-line presets include Qwen built-ins and custom preset CRUD
        presets = await (await cli.get("/api/presets")).json()
        assert len(presets["qwen"]) == 3 and presets["qwen"][0]["id"] == "qwen_auto"
        added = await (await cli.post("/api/presets", json={
            "line": "qwen", "label": "Qwen Rig", "values": {"blocks_to_swap": 8},
        })).json()
        assert added["preset"]["id"] == "qwen_rig"
        assert (await cli.delete("/api/presets/qwen/qwen_rig")).status == 200

        # Qwen state, save, run (stall_timeout=900) and pipeline enqueue
        qstate = await (await cli.get("/api/qwen/state")).json()
        assert qstate["ok"] and {"cache", "train", "test"} <= set(qstate["schemas"])
        assert (await cli.post("/api/qwen/save", json={"train": {"rank": 16}})).status == 200
        qrun = await (await cli.post("/api/qwen/run", json={
            "action": "chain",
            "cache": {"src": "image_dataset", "out": "post_image_dataset/qwen"},
            "train": {"cache": "post_image_dataset/qwen", "output": "output/qwen.safetensors", "algo": "lora"},
        })).json()
        assert [j["label"] for j in qrun["jobs"]] == ["qwen21-cache", "qwen21-train"]
        assert submit.call_args_list[0].kwargs["stall_timeout"] == 900.0
        assert submit.call_args_list[1].kwargs["stall_timeout"] == 900.0

        submit.reset_mock()
        qpipe = await (await cli.post("/api/daemon/enqueue-pipeline", json={
            "line": "qwen", "preset": "qwen_low_vram", "algo": "lokr",
            "src": "images", "cache": "qc", "output": "out.safetensors",
            "chain_cache": True, "not_before": "23:30", "start": False,
        })).json()
        assert [j["label"] for j in qpipe["jobs"]] == ["qwen21-cache", "qwen21-train"]
        assert submit.call_args_list[1].kwargs["config_snapshot"]["blocks_to_swap"] == 12

        # Anima test state, save, run
        submit.reset_mock()
        astate = await (await cli.get("/api/anima/test/state")).json()
        assert astate["ok"] and astate["schema"] and "prompt" in astate["values"]
        assert (await cli.post("/api/anima/test/save", json={"values": {"infer_steps": 24}})).status == 200
        arun = await (await cli.post("/api/anima/test/run", json={
            "values": {"prompt": "1girl, test", "infer_steps": 24, "int8": True, "spectrum": True, "dave": True},
        })).json()
        assert arun["ok"] and arun["job_id"] == "j1"
        argv = submit.call_args.kwargs["argv"]
        assert argv[1].endswith("inference.py") and "--int8" in argv and "--spectrum" in argv and "--dave" in argv

        # Bidirectional TOML draft sync (form -> TOML -> form)
        sync_to = await cli.post(
            "/api/anima/config/lora/sync-source",
            json={"direction": "form_to_toml", "values": {"network_dim": 64}},
        )
        assert sync_to.status == 200
        raw_toml = (await sync_to.json())["raw_toml"]
        assert "network_dim = 64" in raw_toml
        sync_back = await cli.post(
            "/api/anima/config/lora/sync-source",
            json={"direction": "toml_to_form", "raw_toml": raw_toml},
        )
        assert sync_back.status == 200
        assert (await sync_back.json())["merged"]["network_dim"] == 64

        # Models endpoint exposes Qwen local model info
        models_res = await (await cli.get("/api/models")).json()
        assert models_res["qwen_model"]["env_var"] == "ANIMA_QWEN21_MODEL_DIR"


def test_html_guides_contain_no_inline_styles_or_qt_remnants():
    guide_root = ROOT / "gui" / "explanations" / "guides"
    files = list(guide_root.glob("*/*.html"))
    assert len(files) == 40
    for path in files:
        text = path.read_text(encoding="utf-8")
        assert "style=" not in text, f"Inline style found in {path}"
        for banned in ("左侧字段标签", "field label on the left", "Merge tab", "EasyControl tab", "This tab"):
            assert banned not in text, f"Legacy Qt wording {banned!r} in {path}"


@pytest.mark.asyncio
async def test_moss_qwen_preview_and_static_cache_headers(tmp_path):
    from PIL import Image

    src_dir = tmp_path / "imgs"
    src_dir.mkdir()
    Image.new("RGB", (1500, 1000)).save(src_dir / "wide.png")
    Image.new("RGB", (768, 768)).save(src_dir / "square.png")

    dist_dir = tmp_path / "dist"
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "mascots").mkdir(parents=True)
    (dist_dir / "index.html").write_text("<!doctype html><html></html>", encoding="utf-8")
    (dist_dir / "assets" / "app-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (dist_dir / "mascots" / "kohaku.webp").write_bytes(b"RIFF")

    app = create_app(dist_dir=dist_dir)
    async with TestClient(TestServer(app)) as cli:
        # MOSS size preview (stride 16, never upscales 768x768)
        r_moss = await cli.post(
            "/api/moss/t2i/preview",
            json={"source_dir": str(src_dir), "resolution": 1024, "limit": 10},
        )
        assert r_moss.status == 200
        d_moss = await r_moss.json()
        assert d_moss["ok"] and d_moss["total_images"] == 2
        by_name = {it["name"]: it for it in d_moss["items"]}
        assert (by_name["square.png"]["target_w"], by_name["square.png"]["target_h"]) == (768, 768)
        assert by_name["wide.png"]["target_w"] % 16 == 0 and by_name["wide.png"]["target_h"] % 16 == 0
        assert by_name["wide.png"]["target_w"] > by_name["wide.png"]["target_h"]

        # Qwen size preview (stride 32, area ~ resolution^2)
        r_qwen = await cli.post(
            "/api/qwen/preview",
            json={"source_dir": str(src_dir), "resolution": 1024, "limit": 10},
        )
        assert r_qwen.status == 200
        d_qwen = await r_qwen.json()
        assert d_qwen["ok"] and d_qwen["total_images"] == 2
        q_by_name = {it["name"]: it for it in d_qwen["items"]}
        assert (q_by_name["square.png"]["target_w"], q_by_name["square.png"]["target_h"]) == (1024, 1024)
        assert q_by_name["wide.png"]["target_w"] % 32 == 0 and q_by_name["wide.png"]["target_h"] % 32 == 0

        # Empty / missing folder returns cleanly
        r_empty = await cli.post(
            "/api/qwen/preview",
            json={"source_dir": str(tmp_path / "missing"), "resolution": 1024},
        )
        assert r_empty.status == 200 and (await r_empty.json())["total_images"] == 0

        # Static HTTP cache headers
        r_asset = await cli.get("/assets/app-abc123.js")
        assert r_asset.status == 200
        assert "immutable" in r_asset.headers.get("Cache-Control", "")
        r_mascot = await cli.get("/mascots/kohaku.webp")
        assert r_mascot.status == 200
        assert "max-age=86400" in r_mascot.headers.get("Cache-Control", "")
        r_index = await cli.get("/")
        assert r_index.status == 200
        assert r_index.headers.get("Cache-Control") == "no-cache"
