"""CLI entry point for ``python -m gui`` and ``make gui``."""

from __future__ import annotations

import argparse
import logging
import threading
import time
import webbrowser

from aiohttp import web

from gui.core.paths import set_setting
from gui.jobs import daemon as gui_daemon
from gui.web.app import create_app


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="python -m gui",
        description="Launch KoHaKuFurnace (aiohttp + Vue 3).",
    )
    p.add_argument(
        "--host",
        default="127.0.0.1",
        help="Host interface to bind (default: 127.0.0.1; use 0.0.0.0 for LAN/RunPod).",
    )
    p.add_argument(
        "--port",
        type=int,
        default=7865,
        help="HTTP port to listen on (default: 7865).",
    )
    p.add_argument(
        "--mode",
        choices=("anima", "moss", "qwen"),
        default=None,
        help="Optional initial model mode override (anima, moss, or qwen).",
    )
    p.add_argument(
        "--no-browser",
        action="store_true",
        help="Do not automatically open the system web browser on startup.",
    )
    p.add_argument(
        "--no-daemon",
        action="store_true",
        help="Do not auto-start anima_daemon in the background on startup.",
    )
    return p


def _open_browser_soon(url: str) -> None:
    def _go() -> None:
        time.sleep(0.6)
        try:
            webbrowser.open(url)
        except Exception:
            logging.getLogger(__name__).debug("Could not open browser", exc_info=True)

    threading.Thread(target=_go, daemon=True).start()


def main(argv: list[str] | None = None) -> None:
    args = build_parser().parse_args(argv)
    if args.mode:
        set_setting("model_mode", args.mode)

    if not args.no_daemon:
        threading.Thread(
            target=gui_daemon.ensure_daemon_quietly, daemon=True
        ).start()

    browse_host = "127.0.0.1" if args.host in ("0.0.0.0", "::", "") else args.host
    url = f"http://{browse_host}:{args.port}"
    if args.mode:
        url += f"?mode={args.mode}"

    print(f"KoHaKuFurnace → {url}", flush=True)
    if not args.no_browser:
        _open_browser_soon(url)

    app = create_app(host=args.host)
    web.run_app(app, host=args.host, port=args.port, print=None)
