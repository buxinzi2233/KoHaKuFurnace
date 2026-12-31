"""Daemon routes: queue control, job records, log/progress SSE streaming."""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
from pathlib import Path
from urllib.error import HTTPError

from aiohttp import web

from anima_daemon.client import DaemonClient
from anima_daemon.jobs import parse_at
from gui.jobs import daemon as gui_daemon
from gui.jobs.progress import JsonlProgressReader, TqdmProgressTracker


_SAFE_JOB_ID_RE = re.compile(r"[\w-]+")


def _validate_job_id(job_id: str) -> str:
    if not job_id or not _SAFE_JOB_ID_RE.fullmatch(job_id):
        raise ValueError(f"Invalid job ID: {job_id!r}")
    return job_id


def extract_job_id(result: object) -> str:
    if isinstance(result, dict) and "job_id" in result:
        return str(result["job_id"])
    return str(result)


def _parse_job_progress(job_id: str) -> dict | None:
    p_path = gui_daemon.progress_path(job_id)
    if p_path and os.path.isfile(p_path):
        reader = JsonlProgressReader()
        reader.watch(p_path)
        reader.poll()
        if reader.state:
            return reader.state

    log_path = gui_daemon.stdout_path(job_id)
    if log_path and os.path.isfile(log_path):
        tracker = TqdmProgressTracker()
        try:
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                f.seek(0, os.SEEK_END)
                size = f.tell()
                f.seek(max(0, size - 16384))
                tail = f.read()
            for line in tail.splitlines():
                tracker.feed(line)
        except OSError:
            pass
        if tracker.state:
            return tracker.state
    return None


def _tail_log_lines(job_id: str, max_bytes: int = 32768) -> str:
    log_path = gui_daemon.stdout_path(job_id)
    if not log_path or not os.path.isfile(log_path):
        return ""
    try:
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            f.seek(0, os.SEEK_END)
            size = f.tell()
            f.seek(max(0, size - max_bytes))
            return f.read()
    except OSError:
        return ""


def _with_error_summary(job: dict) -> dict:
    chain = job.get("chain_train")
    if chain:
        chain = {
            "method": chain.get("method", ""), "preset": chain.get("preset", ""),
            "methods_subdir": chain.get("methods_subdir"),
            "config_snapshot": gui_daemon.job_summary({**chain, "captured_env": job.get("captured_env")}),
        }
    job = {**job, "config_snapshot": gui_daemon.job_summary(job), "chain_train": chain or None,
           "not_before": job.get("not_before")}
    if job.get("state") in ("error", "failed", "errored"):
        return {**job, "error_summary": gui_daemon.extract_error_summary(job["id"])}
    return job


def _gather_status() -> dict:
    running = gui_daemon.is_running()
    paused = False
    jobs: list[dict] = []
    if running:
        try:
            jobs, paused = gui_daemon.queue_snapshot_passive()
        except gui_daemon.DaemonUnavailable:
            running = False
    if not jobs:
        try:
            from anima_daemon import record as _rec

            jobs = sorted(
                _rec.iter_records(),
                key=lambda r: r.get("submitted_at") or "",
                reverse=True,
            )
        except Exception:  # noqa: BLE001
            jobs = []

    active_id = gui_daemon.active_job_id() if running else None
    if not active_id:
        for j in jobs:
            if j.get("state") in ("running", "paused"):
                active_id = j.get("id")
                break
    progress = _parse_job_progress(active_id) if active_id else None
    return {
        "ok": True,
        "running": running,
        "paused": paused,
        "active_job_id": active_id,
        "progress": progress,
        "jobs": [_with_error_summary(job) for job in jobs[:100]],
    }


def schedule(body: dict) -> dict:
    start, when = body.get("start"), body.get("not_before")
    if start is not None and not isinstance(start, bool):
        raise ValueError("start must be a boolean or null")
    if when is not None and not isinstance(when, str):
        raise ValueError("not_before must be a string or null")
    parse_at(when)
    return {"start": start, "not_before": when or None}


async def handle_pipeline(request: web.Request) -> web.Response:
    from gui.web.routes import anima, moss, qwen

    body = await request.json()
    try:
        if not isinstance(body, dict) or body.get("line") not in ("anima", "moss", "qwen"):
            raise ValueError("Expected line anima, moss, or qwen")
        for key in ("chain_preprocess", "chain_cache"):
            if key in body and not isinstance(body[key], bool):
                raise ValueError(f"{key} must be boolean")
        for key in ("variant", "preset", "path_scope", "output_name", "recipe", "algo", "src", "cache", "output"):
            value = body.get(key)
            if value is not None and (not isinstance(value, str) or "\0" in value):
                raise ValueError(f"Invalid {key}")
        if body["line"] == "anima":
            return await anima.submit_train(body, pipeline=True)
        if body["line"] == "qwen":
            return await qwen.submit_pipeline(body)
        return await moss.submit_pipeline(body)
    except (ValueError, KeyError, TypeError) as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)


async def handle_status(_request: web.Request) -> web.Response:
    return web.json_response(await asyncio.to_thread(_gather_status))


async def handle_ensure(_request: web.Request) -> web.Response:
    try:
        await asyncio.to_thread(gui_daemon.ensure_daemon)
        return web.json_response({"ok": True, "running": True})
    except Exception as exc:  # noqa: BLE001
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_queue_start(_request: web.Request) -> web.Response:
    try:
        await asyncio.to_thread(gui_daemon.start_queue)
        return web.json_response({"ok": True, "paused": False})
    except Exception as exc:  # noqa: BLE001
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_queue_pause(_request: web.Request) -> web.Response:
    try:
        await asyncio.to_thread(gui_daemon.pause_queue)
        return web.json_response({"ok": True, "paused": True})
    except Exception as exc:  # noqa: BLE001
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_job_get(request: web.Request) -> web.Response:
    try:
        job_id = _validate_job_id(request.match_info["id"])
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    rec = await asyncio.to_thread(gui_daemon._read_job_record, job_id)
    if rec is None:
        return web.json_response({"ok": False, "error": f"Job not found: {job_id}"}, status=404)
    rec = await asyncio.to_thread(_with_error_summary, rec)
    tail = await asyncio.to_thread(_tail_log_lines, job_id)
    prog = await asyncio.to_thread(_parse_job_progress, job_id)
    return web.json_response(
        {"ok": True, "job": rec, "log_tail": tail, "progress": prog}
    )


async def handle_job_stop(request: web.Request) -> web.Response:
    try:
        job_id = _validate_job_id(request.match_info["id"])
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    try:
        await asyncio.to_thread(gui_daemon.stop_job, job_id)
        return web.json_response({"ok": True, "job_id": job_id})
    except Exception as exc:  # noqa: BLE001
        return web.json_response({"ok": False, "error": str(exc)}, status=503)


async def handle_job_control(request: web.Request) -> web.Response:
    try:
        job_id = _validate_job_id(request.match_info["id"])
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    client = DaemonClient()
    try:
        if request.match_info["action"] == "pause":
            body = await request.json() if request.can_read_body else {}
            result = await asyncio.to_thread(
                client.pause_job, job_id, release_model=bool(body.get("release_model", False))
            )
        else:
            result = await asyncio.to_thread(client.resume_job, job_id)
    except HTTPError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=exc.code)
    except OSError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=503)
    return web.json_response({"ok": not result.get("error"), **result})


def _metrics(job_id: str) -> list[dict]:
    points = []
    try:
        with open(gui_daemon.progress_path(job_id), encoding="utf-8", errors="replace") as f:
            for line in f:
                try:
                    ev = json.loads(line)
                except ValueError:
                    continue  # The writer may still be appending the last record.
                if not isinstance(ev, dict) or not ev.keys() & {"loss", "lr", "step", "global_step"}:
                    continue
                point = {k: ev.get(k) for k in ("loss", "lr", "epoch", "cmmd", "ts")}
                point["step"] = ev.get("step", ev.get("global_step"))
                points.append(point)
    except FileNotFoundError:
        return []
    if len(points) > 300:
        return [points[i * (len(points) - 1) // 299] for i in range(300)]
    return points


async def handle_job_metrics(request: web.Request) -> web.Response:
    try:
        job_id = _validate_job_id(request.match_info["id"])
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    points = await asyncio.to_thread(_metrics, job_id)
    return web.json_response({"ok": True, "job_id": job_id, "points": points})


class _DaemonStatusHub:
    """Share one poller per app and keep only the latest snapshot for slow clients."""

    def __init__(self) -> None:
        self.subscribers: set[asyncio.Queue[bytes]] = set()
        self.task: asyncio.Task | None = None
        self.latest = b""

    def subscribe(self) -> asyncio.Queue[bytes]:
        queue = asyncio.Queue(maxsize=1)
        self.subscribers.add(queue)
        if self.task is None:
            self.task = asyncio.create_task(self._poll())
        elif self.latest:
            queue.put_nowait(self.latest)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[bytes]) -> None:
        self.subscribers.discard(queue)
        if not self.subscribers and self.task is not None:
            self.task.cancel()
            self.task = None
            self.latest = b""

    async def _poll(self) -> None:
        while self.subscribers:
            try:
                status = await asyncio.to_thread(_gather_status)
                self.latest = f"event: status\ndata: {json.dumps(status)}\n\n".encode()
            except Exception:
                logging.getLogger(__name__).exception("Daemon status poll failed")
                self.latest = b": poll failed\n\n"
            for queue in self.subscribers:
                if queue.full():
                    queue.get_nowait()
                queue.put_nowait(self.latest)
            await asyncio.sleep(1.5)


_STATUS_HUB = web.AppKey("daemon_status_hub", _DaemonStatusHub)


async def _open_sse(request: web.Request) -> web.StreamResponse:
    resp = web.StreamResponse(
        status=200,
        headers={
            "Content-Type": "text/event-stream",
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
    await resp.prepare(request)
    await resp.write(b"retry: 3000\n\n")
    return resp


async def handle_events_sse(request: web.Request) -> web.StreamResponse:
    resp = await _open_sse(request)
    hub = request.app[_STATUS_HUB]
    queue = hub.subscribe()
    last = None
    ticks = 0
    try:
        while request.transport is not None and not request.transport.is_closing():
            payload = await queue.get()
            if payload != last or ticks % 10 == 0:
                await resp.write(payload)
                last = payload
            ticks += 1
    except ConnectionError:
        pass
    finally:
        hub.unsubscribe(queue)
    return resp


def _read_log_chunk(path: Path, pos: int | None) -> tuple[int, list[str]]:
    """A null offset starts a terminal job at its last 128 KiB of complete lines."""
    try:
        with path.open("rb") as f:
            if pos is None:
                size = f.seek(0, os.SEEK_END)
                pos = max(0, size - 128 * 1024)
                if pos:
                    f.seek(pos - 1)
                    if f.readline().endswith(b"\n"):
                        pos = f.tell()
            f.seek(pos)
            chunk = f.read(65536)
            if chunk and not chunk.endswith(b"\n"):
                chunk += f.readline()
            return f.tell(), chunk.decode("utf-8", errors="replace").splitlines()
    except OSError:
        return pos or 0, []


async def handle_job_logs_sse(request: web.Request) -> web.StreamResponse:
    """Stream stdout and progress updates through the last line of a terminal job."""
    try:
        job_id = _validate_job_id(request.match_info["id"])
    except ValueError as exc:
        return web.json_response({"ok": False, "error": str(exc)}, status=400)
    resp = await _open_sse(request)

    log_path = Path(gui_daemon.stdout_path(job_id))
    prog_path = gui_daemon.progress_path(job_id)
    jsonl_reader = JsonlProgressReader()
    jsonl_reader.watch(prog_path)
    tqdm_tracker = TqdmProgressTracker()
    state = await asyncio.to_thread(gui_daemon.read_job_state, job_id)
    pos = None if gui_daemon.is_terminal(state) else 0

    try:
        while True:
            # Sample state before draining so a concurrent exit gets a final pass.
            while True:
                pos, lines = await asyncio.to_thread(_read_log_chunk, log_path, pos)
                if not lines:
                    break
                for line in lines:
                    p = tqdm_tracker.feed(line)
                    if p and not jsonl_reader.active:
                        await resp.write(f"event: progress\ndata: {json.dumps(p)}\n\n".encode())
                data = json.dumps({"lines": lines})
                await resp.write(f"event: log\ndata: {data}\n\n".encode())

            for ev in await asyncio.to_thread(jsonl_reader.poll):
                await resp.write(
                    f"event: progress\ndata: {json.dumps(ev)}\n\n".encode()
                )

            if state and gui_daemon.is_terminal(state):
                await resp.write(
                    f"event: done\ndata: {json.dumps({'job_id': job_id, 'state': state})}\n\n".encode()
                )
                break

            await asyncio.sleep(0.5)
            state = await asyncio.to_thread(gui_daemon.read_job_state, job_id)
    except (asyncio.CancelledError, ConnectionResetError, BrokenPipeError):
        pass
    return resp


def register(app: web.Application) -> None:
    app[_STATUS_HUB] = _DaemonStatusHub()
    app.router.add_post("/api/daemon/enqueue-pipeline", handle_pipeline)
    app.router.add_get("/api/daemon/status", handle_status)
    app.router.add_post("/api/daemon/ensure", handle_ensure)
    app.router.add_post("/api/daemon/queue/start", handle_queue_start)
    app.router.add_post("/api/daemon/queue/pause", handle_queue_pause)
    app.router.add_get("/api/daemon/jobs/{id}", handle_job_get)
    app.router.add_post("/api/daemon/jobs/{id}/stop", handle_job_stop)
    app.router.add_post("/api/daemon/jobs/{id}/{action:pause|resume}", handle_job_control)
    app.router.add_get("/api/daemon/jobs/{id}/metrics", handle_job_metrics)
    app.router.add_get("/api/daemon/events", handle_events_sse)
    app.router.add_get("/api/daemon/jobs/{id}/logs", handle_job_logs_sse)
