"""Qt-free progress parsers for tqdm stdout lines and ``progress.jsonl``.

Used by the Web API bridge to push structured progress updates over SSE.
"""

from __future__ import annotations

import json
import os
import re
import time

TQDM_RE = re.compile(
    r"^(?P<label>.*?):?\s*(?P<pct>\d+)%\|[^|]*\|\s*(?P<cur>\d+)/(?P<tot>\d+)"
    r"(?:[^\[]*\[[^\]]*?(?P<rate>[\d.]+)(?P<unit>it/s|s/it)[^\]]*\])?"
)


def _format_duration(seconds: float) -> str:
    """``M:SS`` under an hour, else ``H:MM:SS`` (tqdm's style)."""
    s = max(0, int(round(seconds)))
    if s < 3600:
        return f"{s // 60}:{s % 60:02d}"
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}:{m:02d}:{sec:02d}"


class TqdmProgressTracker:
    """Parses tqdm output lines into structured progress snapshots."""

    def __init__(self) -> None:
        self._anchor: tuple[float, int, str, int] | None = None
        self.state: dict | None = None

    def reset(self) -> None:
        self._anchor = None
        self.state = None

    def mark_starting(self, label: str) -> dict:
        self._anchor = None
        self.state = {
            "source": "tqdm",
            "label": label,
            "current": 0,
            "total": 0,
            "percent": None,
            "indeterminate": True,
            "rate_s_per_step": None,
            "eta": None,
        }
        return self.state

    def feed(self, line: str) -> dict | None:
        m = TQDM_RE.search(line)
        if not m:
            return None
        cur = int(m.group("cur"))
        tot = int(m.group("tot"))
        label = m.group("label").strip() or "progress"
        spi, eta = self._update_rate(label, cur, tot)
        pct = round(cur * 100.0 / tot, 1) if tot > 0 else None
        self.state = {
            "source": "tqdm",
            "label": label,
            "current": cur,
            "total": tot,
            "percent": pct,
            "indeterminate": tot <= 0,
            "rate_s_per_step": round(spi, 3) if spi is not None else None,
            "eta": eta,
        }
        return self.state

    def _update_rate(
        self, label: str, cur: int, tot: int
    ) -> tuple[float | None, str | None]:
        now = time.monotonic()
        anchor = self._anchor
        if anchor is None or anchor[2] != label or anchor[3] != tot or cur < anchor[1]:
            self._anchor = (now, cur, label, tot) if cur >= 1 else None
            return None, None
        anchor_time, anchor_step, _, _ = anchor
        steps = cur - anchor_step
        if steps <= 0:
            return None, None
        spi = (now - anchor_time) / steps
        remaining = tot - cur
        eta = _format_duration(remaining * spi) if remaining > 0 else None
        return spi, eta


class JsonlProgressReader:
    """Reads ``progress.jsonl`` emitted by ``library/runtime/progress.py``."""

    def __init__(self) -> None:
        self._path: str | None = None
        self._pos = 0
        self._total_steps = 0
        self._active = False
        self._anchor: tuple[float, int] | None = None
        self.state: dict | None = None

    @property
    def active(self) -> bool:
        return self._active

    def watch(self, path: str | None) -> None:
        self._path = path
        self._pos = 0
        self._total_steps = 0
        self._active = False
        self._anchor = None
        self.state = None

    def reset(self) -> None:
        self.watch(None)

    def poll(self) -> list[dict]:
        """Read any complete new events and return structured updates."""
        if not self._path or not os.path.exists(self._path):
            return []
        try:
            with open(self._path, "r", encoding="utf-8") as f:
                f.seek(self._pos)
                chunk = f.read()
                self._pos = f.tell()
        except OSError:
            return []
        out: list[dict] = []
        for line in chunk.splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                ev = json.loads(line)
            except ValueError:
                self._pos -= len(line.encode("utf-8"))
                break
            snap = self._consume(ev)
            if snap is not None:
                out.append(snap)
        return out

    def _consume(self, ev: dict) -> dict | None:
        kind = ev.get("ev")
        if kind == "run_start":
            self._active = True
            self._total_steps = int(ev.get("total_steps") or 0)
            self._anchor = None
            self.state = {
                "source": "jsonl",
                "ev": "run_start",
                "label": "starting…",
                "current": 0,
                "total": self._total_steps,
                "percent": 0.0 if self._total_steps > 0 else None,
                "indeterminate": self._total_steps <= 0,
                "rate_s_per_step": None,
                "eta": None,
                "loss": None,
                "cmmd": None,
                "raw": ev,
            }
            return self.state
        if kind == "step":
            self._active = True
            cur = int(ev.get("global_step") or 0)
            tot = self._total_steps
            spi, eta = self._rate(cur, ev.get("ts"))
            pct = round(cur * 100.0 / tot, 1) if tot > 0 else None
            self.state = {
                "source": "jsonl",
                "ev": "step",
                "label": f"step {cur}/{tot}" if tot > 0 else f"step {cur}",
                "current": cur,
                "total": tot,
                "percent": pct,
                "indeterminate": tot <= 0,
                "rate_s_per_step": round(spi, 3) if spi is not None else None,
                "eta": eta,
                "loss": ev.get("loss"),
                "lr": ev.get("lr"),
                "cmmd": (self.state or {}).get("cmmd"),
                "raw": ev,
            }
            return self.state
        if kind == "val":
            cmmd = ev.get("cmmd")
            if self.state is not None:
                self.state = {**self.state, "ev": "val", "cmmd": cmmd, "raw": ev}
                return self.state
        return None

    def _rate(self, cur: int, ts: float | None) -> tuple[float | None, str | None]:
        clock = ts if ts is not None else time.monotonic()
        if self._anchor is None or cur < self._anchor[1]:
            self._anchor = (clock, cur)
            return None, None
        anchor_time, anchor_step = self._anchor
        steps = cur - anchor_step
        if steps <= 0:
            return None, None
        spi = (clock - anchor_time) / steps
        remaining = self._total_steps - cur
        eta = (
            _format_duration(remaining * spi)
            if self._total_steps > 0 and remaining > 0
            else None
        )
        return spi, eta
